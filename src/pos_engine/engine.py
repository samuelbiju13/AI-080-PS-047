from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from decimal import Decimal

from .catalog import ProductCatalog, ValidationError
from .models import Bill, BillLine, BillState, Unit
from .money import decimal, kilograms, rupees


class PosEngine:
    """Core Week 2 flow: catalogue -> scans -> precedence -> GST -> receipt."""

    def __init__(self, catalog: ProductCatalog) -> None:
        self.catalog = catalog
        self.bills: dict[str, Bill] = {}

    def open_bill(self, bill_id: str, opened_at: datetime, member_id: str | None = None) -> Bill:
        if bill_id in self.bills:
            raise ValidationError(f"bill already exists: {bill_id}")
        bill = Bill(bill_id=bill_id, opened_at=opened_at, member_id=member_id)
        self.bills[bill_id] = bill
        return bill

    def scan_piece(self, bill_id: str, barcode: str, scanned_at: datetime, quantity: int = 1) -> BillLine:
        bill = self._open_bill(bill_id)
        product = self.catalog.get(barcode)
        if product.unit is not Unit.PIECE:
            raise ValidationError("BR-02 weighed product requires WEIGH command")
        if quantity <= 0:
            raise ValidationError("BR-02 quantity must be positive")
        unit_price = min(product.selling_price, product.mrp)
        line = BillLine(len(bill.lines) + 1, product, decimal(quantity), scanned_at, unit_price=unit_price)
        line.base_amount = rupees(unit_price * line.quantity)
        bill.lines.append(line)
        return line

    def scan_weighed(self, bill_id: str, barcode: str, scanned_at: datetime, gross_kg: object) -> BillLine:
        bill = self._open_bill(bill_id)
        product = self.catalog.get(barcode)
        if product.unit is not Unit.KG:
            raise ValidationError("BR-02 piece product requires SCAN command")
        net_weight = kilograms(decimal(gross_kg) - product.tare_kg)
        if net_weight < Decimal("0.005"):
            raise ValidationError("BR-03 net weight must be at least 0.005 KG")
        unit_price = min(product.selling_price, product.mrp)
        line = BillLine(len(bill.lines) + 1, product, net_weight, scanned_at, net_weight, unit_price)
        line.base_amount = rupees(unit_price * net_weight)
        bill.lines.append(line)
        return line

    def void_line(self, bill_id: str, line_id: int) -> None:
        bill = self._open_bill(bill_id)
        line = next((item for item in bill.lines if item.line_id == line_id), None)
        if line is None or line.voided:
            raise ValidationError(f"BR-19 active line not found: {line_id}")
        line.voided = True

    def finalise(self, bill_id: str) -> Bill:
        bill = self._open_bill(bill_id)
        self._apply_item_offers(bill)
        self._calculate_gst(bill)
        taxable_total = sum((line.taxable_amount for line in bill.active_lines), Decimal("0"))
        gst_total = sum(bill.gst_by_rate.values(), Decimal("0"))
        bill.total = rupees(taxable_total + gst_total)
        bill.state = BillState.PAID
        return bill

    def _apply_item_offers(self, bill: Bill) -> None:
        # BR-06 stage 1. A tagged offer group may span SKUs; each completed
        # group of three makes its cheapest unit free (BR-07/BR-08).
        groups: dict[str, list[BillLine]] = defaultdict(list)
        for line in bill.active_lines:
            if line.product.multi_buy_group:
                groups[line.product.multi_buy_group].extend([line] * int(line.quantity))
        for key, units in groups.items():
            for offset in range(0, min(len(units) // 3, 3) * 3, 3):
                trio = units[offset:offset + 3]
                free_line = min(trio, key=lambda item: item.unit_price)
                free_line.discounts["MULTI_BUY"] = free_line.discounts.get("MULTI_BUY", Decimal("0")) + free_line.unit_price
        # BR-09 stage 2: evening clearance, excluding multi-buy consumed units.
        for line in bill.active_lines:
            if line.product.category == "FRESH" and line.scanned_at.hour >= 20 and "MULTI_BUY" not in line.discounts:
                line.discounts["EVENING_CLEARANCE"] = rupees(line.base_amount * Decimal("0.10"))

    def _calculate_gst(self, bill: Bill) -> None:
        taxable_by_rate: dict[Decimal, Decimal] = defaultdict(lambda: Decimal("0"))
        for line in bill.active_lines:
            taxable_by_rate[line.product.gst_rate] += line.taxable_amount
        bill.gst_by_rate = {rate: rupees(value * rate / Decimal("100")) for rate, value in taxable_by_rate.items()}

    def _open_bill(self, bill_id: str) -> Bill:
        try:
            bill = self.bills[bill_id]
        except KeyError as error:
            raise ValidationError(f"unknown bill: {bill_id}") from error
        if bill.state is not BillState.OPEN:
            raise ValidationError("BR-19 paid/cancelled bill cannot be changed")
        return bill
