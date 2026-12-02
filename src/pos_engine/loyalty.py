"""Loyalty points lifecycle: earn later, redeem now, and retain an audit trail."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal, ROUND_FLOOR

from .catalog import ValidationError
from .models import Bill, LoyaltyAccount, PendingLoyaltyCredit
from .money import rupees

POINT_VALUE = Decimal("0.25")
REDEMPTION_BLOCK = 100
MAX_REDEMPTION_RATIO = Decimal("0.20")
EXCLUDED_EARNING_CATEGORIES = {"TOBACCO", "LIQUOR"}


class LoyaltyService:
    def __init__(self) -> None:
        self.accounts: dict[str, LoyaltyAccount] = {}

    def register(self, member_id: str, opening_points: int = 0) -> LoyaltyAccount:
        if opening_points < 0:
            raise ValidationError("BR-13 loyalty points cannot be negative")
        if member_id in self.accounts:
            raise ValidationError(f"loyalty member already exists: {member_id}")
        account = LoyaltyAccount(member_id, opening_points)
        self.accounts[member_id] = account
        return account

    def release_matured_points(self, as_of: datetime) -> None:
        for account in self.accounts.values():
            matured = [credit for credit in account.pending_credits if credit.available_at <= as_of]
            account.available_points += sum(credit.points for credit in matured)
            account.pending_credits = [credit for credit in account.pending_credits if credit.available_at > as_of]

    def request_redemption(self, bill: Bill, points: int, at: datetime) -> None:
        if bill.member_id is None:
            raise ValidationError("BR-13 redemption requires a loyalty member")
        self.release_matured_points(at)
        account = self._account(bill.member_id)
        if points <= 0 or points % REDEMPTION_BLOCK != 0:
            raise ValidationError("BR-13 redemption must be a positive multiple of 100 points")
        if points > account.available_points:
            raise ValidationError("BR-13 insufficient available loyalty points")
        bill.requested_redemption_points = points

    def apply_redemption(self, bill: Bill, pre_gst_subtotal: Decimal) -> Decimal:
        """Validate final cap, burn points, and return the rupee discount to allocate."""
        if not bill.requested_redemption_points:
            return Decimal("0")
        account = self._account(bill.member_id)
        requested_value = rupees(Decimal(bill.requested_redemption_points) * POINT_VALUE)
        max_value = rupees(pre_gst_subtotal * MAX_REDEMPTION_RATIO)
        if requested_value > max_value:
            raise ValidationError("BR-13 redemption exceeds the 20% bill cap")
        account.available_points -= bill.requested_redemption_points
        account.total_redeemed_points += bill.requested_redemption_points
        bill.redeemed_points = bill.requested_redemption_points
        return requested_value

    def create_pending_earn(self, bill: Bill) -> int:
        if bill.member_id is None or bill.total is None or bill.paid_at is None:
            return 0
        qualifying_taxable = sum(
            (line.taxable_amount for line in bill.active_lines if line.product.category not in EXCLUDED_EARNING_CATEGORIES),
            Decimal("0"),
        )
        # Apply the relevant GST rate to each eligible item. GST is rounded per
        # rate at bill level for payment; the same unrounded basis is adequate
        # for the integer point threshold and prevents per-item tax rounding.
        qualifying_post_gst = sum(
            (line.taxable_amount * (Decimal("1") + line.product.gst_rate / Decimal("100"))
             for line in bill.active_lines if line.product.category not in EXCLUDED_EARNING_CATEGORIES),
            Decimal("0"),
        )
        points = int((qualifying_post_gst / Decimal("100")).to_integral_value(rounding=ROUND_FLOOR))
        if points:
            self._account(bill.member_id).pending_credits.append(
                PendingLoyaltyCredit(bill.bill_id, points, bill.paid_at + timedelta(days=7))
            )
        bill.pending_loyalty_points = points
        return points

    def reduce_pending_earn(self, bill: Bill, refund_taxable_amount: Decimal) -> None:
        """Return-window refunds reduce unvested earn points before they mature."""
        if bill.member_id is None or not bill.pending_loyalty_points or bill.paid_at is None:
            return
        account = self._account(bill.member_id)
        original_qualifying = sum(
            (line.taxable_amount for line in bill.active_lines if line.product.category not in EXCLUDED_EARNING_CATEGORIES),
            Decimal("0"),
        )
        if original_qualifying <= 0:
            return
        reduction = int((Decimal(bill.pending_loyalty_points) * refund_taxable_amount / original_qualifying).to_integral_value(rounding=ROUND_FLOOR))
        if not reduction:
            return
        for credit in account.pending_credits:
            if credit.source_bill_id == bill.bill_id:
                applied = min(credit.points, reduction)
                credit.points -= applied
                bill.pending_loyalty_points -= applied
                break
        account.pending_credits = [credit for credit in account.pending_credits if credit.points > 0]

    def _account(self, member_id: str | None) -> LoyaltyAccount:
        if member_id is None or member_id not in self.accounts:
            raise ValidationError("BR-13 unknown loyalty member")
        return self.accounts[member_id]
