from datetime import datetime
from decimal import Decimal
import unittest

from pos_engine.catalog import ProductCatalog, ValidationError
from pos_engine.commands import run_command_file
from pos_engine.engine import PosEngine
from pos_engine.models import Product, Unit


def product(**changes):
    values = dict(
        barcode="100", name="Item", mrp=Decimal("1000"), selling_price=Decimal("100"),
        gst_rate=Decimal("0"), unit=Unit.PIECE, category="GROCERY",
    )
    values.update(changes)
    return Product(**values)


class Member3ServiceTests(unittest.TestCase):
    def test_BR_13_redeems_only_available_points_and_records_burn(self):
        engine = PosEngine(ProductCatalog([product()]))
        engine.register_member("M-1", opening_points=100)
        engine.open_bill("B-1", datetime(2026, 1, 1, 10), member_id="M-1")
        engine.scan_piece("B-1", "100", datetime(2026, 1, 1, 10), quantity=2)
        engine.redeem_points("B-1", 100, datetime(2026, 1, 1, 10))
        bill = engine.finalise("B-1", datetime(2026, 1, 1, 10))
        self.assertEqual(bill.redeemed_points, 100)
        self.assertEqual(bill.total, Decimal("175.00"))
        self.assertEqual(engine.loyalty.accounts["M-1"].available_points, 0)

    def test_BR_13_rejects_redemption_above_20_percent_cap(self):
        engine = PosEngine(ProductCatalog([product()]))
        engine.register_member("M-1", opening_points=100)
        engine.open_bill("B-1", datetime(2026, 1, 1, 10), member_id="M-1")
        engine.scan_piece("B-1", "100", datetime(2026, 1, 1, 10))
        engine.redeem_points("B-1", 100, datetime(2026, 1, 1, 10))
        with self.assertRaisesRegex(ValidationError, "20%"):
            engine.finalise("B-1", datetime(2026, 1, 1, 10))
        bill = engine.bills["B-1"]
        self.assertEqual(bill.state.value, "OPEN")
        self.assertEqual(bill.lines[0].discounts, {})

    def test_BR_15_earns_points_only_after_return_window(self):
        engine = PosEngine(ProductCatalog([product(selling_price=Decimal("100"))]))
        engine.register_member("M-1")
        engine.open_bill("B-1", datetime(2026, 1, 1, 10), member_id="M-1")
        engine.scan_piece("B-1", "100", datetime(2026, 1, 1, 10), quantity=5)
        bill = engine.finalise("B-1", datetime(2026, 1, 1, 10))
        self.assertEqual(bill.pending_loyalty_points, 5)
        engine.settle_loyalty(datetime(2026, 1, 8, 9, 59))
        self.assertEqual(engine.loyalty.accounts["M-1"].available_points, 0)
        engine.settle_loyalty(datetime(2026, 1, 8, 10))
        self.assertEqual(engine.loyalty.accounts["M-1"].available_points, 5)

    def test_BR_15_excludes_tobacco_and_liquor_from_earn(self):
        engine = PosEngine(ProductCatalog([product(category="TOBACCO", selling_price=Decimal("500"))]))
        engine.register_member("M-1")
        engine.open_bill("B-1", datetime(2026, 1, 1, 10), member_id="M-1")
        engine.scan_piece("B-1", "100", datetime(2026, 1, 1, 10))
        self.assertEqual(engine.finalise("B-1").pending_loyalty_points, 0)

    def test_BR_16_rejects_weighed_return_and_late_return(self):
        weighted = product(unit=Unit.KG, tare_kg=Decimal("0"))
        engine = PosEngine(ProductCatalog([weighted]))
        engine.open_bill("B-1", datetime(2026, 1, 1, 10))
        engine.scan_weighed("B-1", "100", datetime(2026, 1, 1, 10), "1.000")
        engine.finalise("B-1", datetime(2026, 1, 1, 10))
        with self.assertRaisesRegex(ValidationError, "weighed"):
            engine.process_return("R-1", "B-1", datetime(2026, 1, 2, 10), [{"line_id": 1, "quantity": 1}])
        with self.assertRaisesRegex(ValidationError, "window"):
            engine.process_return("R-2", "B-1", datetime(2026, 1, 8, 22, 1), [{"line_id": 1, "quantity": 1}])

    def test_BR_17_deducts_retained_free_item_when_return_breaks_group(self):
        products = [
            product(barcode="A", selling_price=Decimal("30"), multi_buy_group="OFFER"),
            product(barcode="B", selling_price=Decimal("20"), multi_buy_group="OFFER"),
            product(barcode="C", selling_price=Decimal("40"), multi_buy_group="OFFER"),
        ]
        engine = PosEngine(ProductCatalog(products))
        engine.open_bill("B-1", datetime(2026, 1, 1, 10))
        for code in ("A", "B", "C"):
            engine.scan_piece("B-1", code, datetime(2026, 1, 1, 10))
        engine.finalise("B-1", datetime(2026, 1, 1, 10))
        note = engine.process_return("R-1", "B-1", datetime(2026, 1, 2, 10), [{"line_id": 1, "quantity": 1}])
        self.assertEqual(note.group_break_adjustment, Decimal("20.00"))
        self.assertEqual(note.refund_total, Decimal("10.00"))

    def test_edge_returning_the_free_multi_buy_item_refunds_zero(self):
        products = [
            product(barcode="A", selling_price=Decimal("30"), multi_buy_group="OFFER"),
            product(barcode="B", selling_price=Decimal("20"), multi_buy_group="OFFER"),
            product(barcode="C", selling_price=Decimal("40"), multi_buy_group="OFFER"),
        ]
        engine = PosEngine(ProductCatalog(products))
        engine.open_bill("B-1", datetime(2026, 1, 1, 10))
        for code in ("A", "B", "C"):
            engine.scan_piece("B-1", code, datetime(2026, 1, 1, 10))
        engine.finalise("B-1", datetime(2026, 1, 1, 10))
        note = engine.process_return("R-free", "B-1", datetime(2026, 1, 2, 10), [{"line_id": 2, "quantity": 1}])
        self.assertEqual(note.refund_total, Decimal("0.00"))

    def test_edge_return_on_day_seven_at_store_closing_is_accepted(self):
        engine = PosEngine(ProductCatalog([product()]))
        engine.open_bill("B-1", datetime(2026, 1, 1, 10))
        engine.scan_piece("B-1", "100", datetime(2026, 1, 1, 10))
        engine.finalise("B-1", datetime(2026, 1, 1, 10))
        note = engine.process_return("R-1", "B-1", datetime(2026, 1, 8, 22, 0), [{"line_id": 1, "quantity": 1}])
        self.assertEqual(note.refund_total, Decimal("100.00"))

    def test_BR_18_z_report_keeps_refunds_separate(self):
        engine = PosEngine(ProductCatalog([product()]))
        engine.open_bill("B-1", datetime(2026, 1, 1, 10))
        engine.scan_piece("B-1", "100", datetime(2026, 1, 1, 10))
        engine.finalise("B-1", datetime(2026, 1, 1, 10))
        engine.process_return("R-1", "B-1", datetime(2026, 1, 2, 10), [{"line_id": 1, "quantity": 1}])
        report = engine.z_report(datetime(2026, 1, 1).date())
        self.assertEqual(report.bill_count, 1)
        self.assertEqual(report.return_count, 0)
        self.assertEqual(report.net_till_total, Decimal("100.00"))
        report = engine.z_report(datetime(2026, 1, 2).date())
        self.assertEqual(report.return_count, 1)
        self.assertEqual(report.net_till_total, Decimal("-100.00"))

    def test_command_file_orchestrates_member3_happy_path(self):
        engine = PosEngine(ProductCatalog([product(selling_price=Decimal("55"), gst_rate=Decimal("5"))]))
        from pathlib import Path
        import tempfile

        commands = '''
{"action":"REGISTER_MEMBER","member_id":"M-1","opening_points":100}
{"action":"OPEN_BILL","bill_id":"B-1","member_id":"M-1","at":"2026-01-01T10:00:00"}
{"action":"SCAN","bill_id":"B-1","barcode":"100","quantity":4,"at":"2026-01-01T10:01:00"}
{"action":"REDEEM_POINTS","bill_id":"B-1","points":100,"at":"2026-01-01T10:02:00"}
{"action":"FINALISE","bill_id":"B-1","at":"2026-01-01T10:03:00"}
{"action":"RETURN","return_id":"R-1","original_bill_id":"B-1","items":[{"line_id":1,"quantity":1}],"at":"2026-01-02T10:00:00"}
{"action":"Z_REPORT","date":"2026-01-02"}
'''.strip()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "commands.jsonl"
            path.write_text(commands, encoding="utf-8")
            output = "\n".join(run_command_file(engine, path))
        self.assertIn("LOYALTY BURNED 100 POINTS", output)
        self.assertIn("RETURN R-1", output)
        self.assertIn("Z REPORT 2026-01-02", output)


if __name__ == "__main__":
    unittest.main()
