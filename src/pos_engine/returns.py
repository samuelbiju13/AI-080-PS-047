"""Original-bill return processing. Paid bills remain immutable financial records."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from decimal import Decimal

from .catalog import ValidationError
from .models import Bill, BillState, ReturnLine, ReturnNote, Unit
from .money import rupees


class ReturnService:
    def __init__(self, store_closing_time: time = time(22, 0)) -> None:
        self.store_closing_time = store_closing_time
        self.return_notes: dict[str, ReturnNote] = {}
        self._returned_quantities: dict[tuple[str, int], Decimal] = {}

    def process(self, return_id: str, original_bill: Bill, created_at: datetime, items: list[dict]) -> ReturnNote:
        if return_id in self.return_notes:
            raise ValidationError(f"return already exists: {return_id}")
        self._validate_window(original_bill, created_at)
        selected: list[tuple] = []
        for item in items:
            line = next((candidate for candidate in original_bill.active_lines if candidate.line_id == int(item["line_id"])), None)
            if line is None:
                raise ValidationError(f"BR-16 original line not found: {item['line_id']}")
            if line.product.unit is Unit.KG:
                raise ValidationError("BR-16 weighed items are not returnable")
            quantity = Decimal(str(item.get("quantity", 1)))
            if quantity <= 0 or quantity != quantity.to_integral_value():
                raise ValidationError("BR-16 return quantity must be a positive whole number")
            previously_returned = self._returned_quantities.get((original_bill.bill_id, line.line_id), Decimal("0"))
            if quantity + previously_returned > line.quantity:
                raise ValidationError("BR-16 return quantity exceeds original unreturned quantity")
            selected.append((line, quantity))
        if not selected:
            raise ValidationError("BR-16 return must include at least one item")

        return_lines = [ReturnLine(line.line_id, quantity, rupees(line.taxable_amount * quantity / line.quantity)) for line, quantity in selected]
        group_adjustment = self._group_break_adjustment(original_bill, selected)
        unadjusted_refund = sum((line.refund_amount for line in return_lines), Decimal("0"))
        note = ReturnNote(
            return_id=return_id,
            original_bill_id=original_bill.bill_id,
            created_at=created_at,
            lines=return_lines,
            group_break_adjustment=group_adjustment,
            refund_total=max(Decimal("0"), rupees(unadjusted_refund - group_adjustment)),
        )
        for line, quantity in selected:
            key = (original_bill.bill_id, line.line_id)
            self._returned_quantities[key] = self._returned_quantities.get(key, Decimal("0")) + quantity
        self.return_notes[return_id] = note
        return note

    def _validate_window(self, bill: Bill, created_at: datetime) -> None:
        if bill.state is not BillState.PAID or bill.paid_at is None:
            raise ValidationError("BR-16 returns require an original paid bill")
        if created_at < bill.paid_at:
            raise ValidationError("BR-16 return cannot predate the original bill")
        final_date = bill.paid_at.date() + timedelta(days=7)
        if created_at.date() > final_date or (created_at.date() == final_date and created_at.time() > self.store_closing_time):
            raise ValidationError("BR-16 return window has closed")

    def _group_break_adjustment(self, bill: Bill, selected: list[tuple]) -> Decimal:
        selected_ids = {line.line_id for line, _ in selected}
        adjustment = Decimal("0")
        for group in bill.multi_buy_groups:
            free_lines = [line for line in bill.active_lines if line.line_id in group and line.discounts.get("MULTI_BUY", Decimal("0")) > 0]
            paid_returned = any(line_id in selected_ids and line.discounts.get("MULTI_BUY", Decimal("0")) == 0 for line_id in group for line in bill.active_lines if line.line_id == line_id)
            free_retained = any(free.line_id not in selected_ids and self._returned_quantities.get((bill.bill_id, free.line_id), Decimal("0")) < free.quantity for free in free_lines)
            if paid_returned and free_retained:
                adjustment += sum((free.discounts["MULTI_BUY"] for free in free_lines), Decimal("0"))
        return rupees(adjustment)
