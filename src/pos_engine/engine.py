from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from decimal import Decimal

from .catalog import ProductCatalog, ValidationError
from .models import Bill, BillLine, BillState, Unit
from .money import decimal, kilograms, rupees
from .loyalty import LoyaltyService
from .reporting import ZReport, create_z_report
from .returns import ReturnService


class PosEngine:
    """Core Week 2 flow: catalogue -> scans -> precedence -> GST -> receipt."""

    def __init__(self, catalog: ProductCatalog) -> None:
        self.catalog = catalog
        self.bills: dict[str, Bill] = {}
        self.loyalty = LoyaltyService()
        self.returns = ReturnService()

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

    def register_member(self, member_id: str, opening_points: int = 0) -> None:
        self.loyalty.register(member_id, opening_points)

    def redeem_points(self, bill_id: str, points: int, at: datetime) -> None:
        self.loyalty.request_redemption(self._open_bill(bill_id), points, at)

    def apply_coupon(self, bill_id: str, kind: str, value: object) -> None:
        bill = self._open_bill(bill_id)
        if bill.coupon_kind is not None:
            raise ValidationError("BR-11 only one coupon is allowed per bill")
        normalised_kind = kind.upper()
        if normalised_kind not in {"PERCENT", "FIXED"}:
            raise ValidationError("BR-11 coupon type must be PERCENT or FIXED")
        amount = decimal(value)
        if amount <= 0:
            raise ValidationError("BR-11 coupon value must be positive")
        bill.coupon_kind = normalised_kind
        bill.coupon_value = amount

    def finalise(self, bill_id: str, paid_at: datetime | None = None) -> Bill:
        bill = self._open_bill(bill_id)
        # BR-20: a rejected payment/finalisation must leave an OPEN bill in the
        # exact state it had before finalisation started.
        discount_snapshot = [dict(line.discounts) for line in bill.lines]
        base_amount_snapshot = [line.base_amount for line in bill.lines]
        consumed_snapshot = [line.item_offer_consumed_quantity for line in bill.lines]
        group_snapshot = [list(group) for group in bill.multi_buy_groups]
        bill_discount_snapshot = dict(bill.bill_discounts)
        try:
            self._apply_item_offers(bill)
            self._apply_coupon(bill)
            self._apply_threshold_discount(bill)
            self._apply_redemption(bill)
            self._calculate_gst(bill)
            taxable_total = sum((line.taxable_amount for line in bill.active_lines), Decimal("0"))
            gst_total = sum(bill.gst_by_rate.values(), Decimal("0"))
            bill.total = rupees(taxable_total + gst_total)
            bill.state = BillState.PAID
            bill.paid_at = paid_at or bill.opened_at
            self.loyalty.create_pending_earn(bill)
            return bill
        except Exception:
            for line, discounts in zip(bill.lines, discount_snapshot):
                line.discounts = discounts
            for line, base_amount, consumed in zip(bill.lines, base_amount_snapshot, consumed_snapshot):
                line.base_amount = base_amount
                line.item_offer_consumed_quantity = consumed
            bill.multi_buy_groups = group_snapshot
            bill.bill_discounts = bill_discount_snapshot
            bill.gst_by_rate = {}
            bill.total = None
            bill.paid_at = None
            bill.redeemed_points = 0
            raise

    def process_return(self, return_id: str, original_bill_id: str, created_at: datetime, items: list[dict]):
        try:
            bill = self.bills[original_bill_id]
        except KeyError as error:
            raise ValidationError(f"BR-16 unknown original bill: {original_bill_id}") from error
        note = self.returns.process(return_id, bill, created_at, items)
        taxable_refund = sum((line.refund_amount for line in note.lines), Decimal("0"))
        self.loyalty.reduce_pending_earn(bill, taxable_refund)
        return note

    def settle_loyalty(self, as_of: datetime) -> None:
        self.loyalty.release_matured_points(as_of)

    def z_report(self, business_date) -> ZReport:
        return create_z_report(business_date, list(self.bills.values()), list(self.returns.return_notes.values()))

    def _apply_item_offers(self, bill: Bill) -> None:
        # BR-06 stage 1. A tagged offer group may span SKUs; each completed
        # group of three makes its cheapest unit free (BR-07/BR-08).
        groups: dict[str, list[BillLine]] = defaultdict(list)
        for line in bill.active_lines:
            if line.product.multi_buy_group and line.product.unit is Unit.PIECE:
                groups[line.product.multi_buy_group].extend([line] * int(line.quantity))
        for key, units in groups.items():
            for offset in range(0, min(len(units) // 3, 3) * 3, 3):
                trio = units[offset:offset + 3]
                free_line = min(trio, key=lambda item: item.unit_price)
                free_line.discounts["MULTI_BUY"] = free_line.discounts.get("MULTI_BUY", Decimal("0")) + free_line.unit_price
                bill.multi_buy_groups.append([item.line_id for item in trio])
                for item in trio:
                    item.item_offer_consumed_quantity += Decimal("1")
        # BR-09 stage 2: evening clearance, excluding multi-buy consumed units.
        for line in bill.active_lines:
            remaining = line.quantity - line.item_offer_consumed_quantity
            if line.product.category == "FRESH" and line.scanned_at.hour >= 20 and remaining > 0:
                line.discounts["EVENING_CLEARANCE"] = rupees(line.unit_price * remaining * Decimal("0.10"))
                line.item_offer_consumed_quantity += remaining
        # BR-10 stage 3. Member price replaces the ordinary unit price for the
        # still-eligible quantity. Earlier multi-buy/clearance units remain
        # untouched by member pricing.
        if bill.member_id is not None:
            for line in bill.active_lines:
                remaining = line.quantity - line.item_offer_consumed_quantity
                product = line.product
                if remaining > 0 and product.member_pricing and product.member_price is not None:
                    member_unit_price = min(product.member_price, product.mrp)
                    line.base_amount = rupees(line.base_amount + (member_unit_price - line.unit_price) * remaining)
                    line.item_offer_consumed_quantity += remaining

    def _apply_coupon(self, bill: Bill) -> None:
        if bill.coupon_kind is None or bill.coupon_value is None:
            return
        subtotal = sum((line.taxable_amount for line in bill.active_lines), Decimal("0"))
        if bill.coupon_kind == "PERCENT":
            discount = min(rupees(subtotal * bill.coupon_value / Decimal("100")), Decimal("200.00"))
        else:
            if subtotal < bill.coupon_value * Decimal("3"):
                raise ValidationError("BR-11 fixed coupon requires subtotal >= 3x its value")
            discount = rupees(bill.coupon_value)
        self._allocate_bill_discount(bill, "COUPON", discount)

    def _apply_threshold_discount(self, bill: Bill) -> None:
        # BR-12 executes after coupon and is intentionally non-cumulative.
        subtotal = sum((line.taxable_amount for line in bill.active_lines), Decimal("0"))
        if subtotal >= Decimal("5000"):
            self._allocate_bill_discount(bill, "BILL_THRESHOLD", Decimal("300.00"))
        elif subtotal >= Decimal("2000"):
            self._allocate_bill_discount(bill, "BILL_THRESHOLD", Decimal("100.00"))

    def _apply_redemption(self, bill: Bill) -> None:
        pre_gst_subtotal = sum((line.taxable_amount for line in bill.active_lines), Decimal("0"))
        redemption = self.loyalty.apply_redemption(bill, pre_gst_subtotal)
        if not redemption:
            return
        self._allocate_bill_discount(bill, "LOYALTY_REDEMPTION", redemption)

    @staticmethod
    def _allocate_bill_discount(bill: Bill, rule: str, amount: Decimal) -> None:
        eligible = [line for line in bill.active_lines if line.taxable_amount > 0]
        subtotal = sum((line.taxable_amount for line in eligible), Decimal("0"))
        if not eligible or amount > subtotal:
            raise ValidationError(f"cannot allocate {rule} discount")
        allocations: dict[int, Decimal] = {}
        for line in eligible:
            allocation = rupees(amount * line.taxable_amount / subtotal)
            allocations[line.line_id] = allocation
        residual = amount - sum(allocations.values(), Decimal("0"))
        # Deterministically reconcile rounding to the highest-value line; line
        # order resolves equal values. This keeps allocation totals exact.
        priority_line = sorted(eligible, key=lambda line: (-line.taxable_amount, line.line_id))[0]
        allocations[priority_line.line_id] += residual
        for line in eligible:
            allocation = allocations[line.line_id]
            line.discounts[rule] = line.discounts.get(rule, Decimal("0")) + allocation
        bill.bill_discounts[rule] = bill.bill_discounts.get(rule, Decimal("0")) + amount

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
