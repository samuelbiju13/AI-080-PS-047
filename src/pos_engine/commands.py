from __future__ import annotations

import json
from datetime import datetime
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
            elif action == "SCAN":
                engine.scan_piece(command["bill_id"], command["barcode"], timestamp, int(command.get("quantity", 1)))
            elif action == "WEIGH":
                engine.scan_weighed(command["bill_id"], command["barcode"], timestamp, command["gross_kg"])
            elif action == "VOID":
                engine.void_line(command["bill_id"], int(command["line_id"]))
            elif action == "FINALISE":
                output.append(render_bill(engine.finalise(command["bill_id"])))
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
    return "\n".join(lines)
