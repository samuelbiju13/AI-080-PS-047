from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

from .engine import PosEngine


def run_command_file(engine: PosEngine, path: str | Path) -> list[str]:
    """Execute one JSON object per line and return rendered completed bills."""
    output: list[str] = []
    with open(path, encoding="utf-8") as source:
        for number, raw in enumerate(source, start=1):
            if not raw.strip() or raw.lstrip().startswith("#"):
                continue
            command = json.loads(raw)
            action = command["action"].upper()
            timestamp = datetime.fromisoformat(command.get("at", "2026-01-01T10:00:00"))
            if action == "OPEN_BILL":
                engine.open_bill(command["bill_id"], timestamp, command.get("member_id"))
            elif action == "REGISTER_MEMBER":
                engine.register_member(command["member_id"], int(command.get("opening_points", 0)))
            elif action == "SCAN":
                engine.scan_piece(command["bill_id"], command["barcode"], timestamp, int(command.get("quantity", 1)))
            elif action == "WEIGH":
                engine.scan_weighed(command["bill_id"], command["barcode"], timestamp, command["gross_kg"])
            elif action == "VOID":
                engine.void_line(command["bill_id"], int(command["line_id"]))
            elif action == "REDEEM_POINTS":
                engine.redeem_points(command["bill_id"], int(command["points"]), timestamp)
            elif action == "COUPON":
                engine.apply_coupon(command["bill_id"], command["kind"], command["value"])
            elif action == "FINALISE":
                output.append(render_bill(engine.finalise(command["bill_id"], timestamp)))
            elif action == "RETURN":
                output.append(render_return(engine.process_return(command["return_id"], command["original_bill_id"], timestamp, command["items"])))
            elif action == "SETTLE_LOYALTY":
                engine.settle_loyalty(timestamp)
            elif action == "Z_REPORT":
                output.append(render_z_report(engine.z_report(date.fromisoformat(command["date"]))))
            else:
                raise ValueError(f"line {number}: unsupported action {action}")
    return output


def render_bill(bill) -> str:
    lines = [f"BILL {bill.bill_id}", "ITEMS"]
    for line in bill.active_lines:
        measure = f"{line.net_weight_kg:.3f} KG" if line.net_weight_kg is not None else f"{line.quantity:g} PCS"
        lines.append(f"{line.product.barcode} {measure} BASE {line.base_amount:.2f} NET {line.taxable_amount:.2f}")
        for rule, amount in line.discounts.items():
            lines.append(f"  OFFER {rule} -{amount:.2f}")
    lines.append("GST")
    for rate, amount in sorted(bill.gst_by_rate.items()):
        lines.append(f"{rate:g}% {amount:.2f}")
    lines.append(f"TOTAL {bill.total:.2f}")
    for rule, amount in bill.bill_discounts.items():
        lines.append(f"BILL OFFER {rule} -{amount:.2f}")
    if bill.redeemed_points:
        lines.append(f"LOYALTY BURNED {bill.redeemed_points} POINTS")
    if bill.pending_loyalty_points:
        lines.append(f"LOYALTY PENDING {bill.pending_loyalty_points} POINTS")
    return "\n".join(lines)


def render_return(note) -> str:
    lines = [f"RETURN {note.return_id}", f"ORIGINAL BILL {note.original_bill_id}"]
    for line in note.lines:
        lines.append(f"LINE {line.original_line_id} QTY {line.quantity:g} REFUND {line.refund_amount:.2f}")
    if note.group_break_adjustment:
        lines.append(f"MULTI_BUY_GROUP_BREAK -{note.group_break_adjustment:.2f}")
    lines.append(f"REFUND TOTAL {note.refund_total:.2f}")
    return "\n".join(lines)


def render_z_report(report) -> str:
    lines = [f"Z REPORT {report.business_date.isoformat()}", f"BILLS {report.bill_count}", f"RETURNS {report.return_count}"]
    lines.extend(f"GST {rate:g}% {amount:.2f}" for rate, amount in sorted(report.gst_by_rate.items()))
    lines.extend([
        f"SALES {report.gross_sales:.2f}",
        f"DISCOUNTS {report.discounts:.2f}",
        f"REFUNDS {report.refunds:.2f}",
        f"LOYALTY BURNED {report.loyalty_points_burned}",
        f"LOYALTY PENDING {report.loyalty_points_pending}",
        f"NET TILL {report.net_till_total:.2f}",
    ])
    return "\n".join(lines)
