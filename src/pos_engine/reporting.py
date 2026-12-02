"""Daily till reconciliation with sales and return records kept distinct."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from .models import Bill, ReturnNote
from .money import rupees


@dataclass
class ZReport:
    business_date: date
    bill_count: int = 0
    return_count: int = 0
    gross_sales: Decimal = Decimal("0")
    discounts: Decimal = Decimal("0")
    gst_by_rate: dict[Decimal, Decimal] = field(default_factory=dict)
    refunds: Decimal = Decimal("0")
    loyalty_points_burned: int = 0
    loyalty_points_pending: int = 0

    @property
    def net_till_total(self) -> Decimal:
        return rupees(self.gross_sales - self.refunds)


def create_z_report(business_date: date, bills: list[Bill], returns: list[ReturnNote]) -> ZReport:
    report = ZReport(business_date)
    gst = defaultdict(lambda: Decimal("0"))
    for bill in bills:
        if bill.paid_at is None or bill.paid_at.date() != business_date:
            continue
        report.bill_count += 1
        report.gross_sales += bill.total or Decimal("0")
        report.discounts += sum((line.discount_total for line in bill.active_lines), Decimal("0"))
        report.loyalty_points_burned += bill.redeemed_points
        report.loyalty_points_pending += bill.pending_loyalty_points
        for rate, value in bill.gst_by_rate.items():
            gst[rate] += value
    for note in returns:
        if note.created_at.date() == business_date:
            report.return_count += 1
            report.refunds += note.refund_total
    report.gross_sales = rupees(report.gross_sales)
    report.discounts = rupees(report.discounts)
    report.refunds = rupees(report.refunds)
    report.gst_by_rate = {rate: rupees(value) for rate, value in gst.items()}
    return report
