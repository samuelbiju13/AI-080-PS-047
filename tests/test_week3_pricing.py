from datetime import datetime
from decimal import Decimal
import unittest

from pos_engine.catalog import ProductCatalog, ValidationError
from pos_engine.engine import PosEngine
from pos_engine.models import Product, Unit


def product(**changes):
    values = dict(
        barcode="P-1", name="Product", mrp=Decimal("1000"), selling_price=Decimal("100"),
        gst_rate=Decimal("5"), unit=Unit.PIECE, category="GROCERY",
    )
    values.update(changes)
    return Product(**values)


class Week3PricingTests(unittest.TestCase):
    def open_with(self, products, member_id=None):
        engine = PosEngine(ProductCatalog(products))
        if member_id:
            engine.register_member(member_id, opening_points=1000)
        engine.open_bill("B-1", datetime(2026, 1, 1, 10), member_id=member_id)
        return engine

    def test_BR_01_rejects_invalid_catalog_rate_and_duplicate_barcode(self):
        with self.assertRaisesRegex(ValidationError, "GST"):
            ProductCatalog([product(gst_rate=Decimal("28"))])
        with self.assertRaisesRegex(ValidationError, "duplicate"):
            ProductCatalog([product(), product()])

    def test_BR_02_rejects_unknown_barcode_and_wrong_unit(self):
        engine = self.open_with([product(), product(barcode="W", unit=Unit.KG)])
        with self.assertRaisesRegex(ValidationError, "unknown barcode"):
            engine.scan_piece("B-1", "MISSING", datetime(2026, 1, 1, 10))
        with self.assertRaisesRegex(ValidationError, "WEIGH"):
            engine.scan_piece("B-1", "W", datetime(2026, 1, 1, 10))

    def test_BR_04_rounds_weighed_price_half_up_to_paisa(self):
        engine = self.open_with([product(unit=Unit.KG, selling_price=Decimal("10.01"), tare_kg=Decimal("0"))])
        line = engine.scan_weighed("B-1", "P-1", datetime(2026, 1, 1, 10), "0.005")
        self.assertEqual(line.base_amount, Decimal("0.05"))

    def test_BR_08_fourth_multi_buy_item_starts_new_group(self):
        products = [
            product(barcode="A", selling_price=Decimal("30"), multi_buy_group="O"),
            product(barcode="B", selling_price=Decimal("20"), multi_buy_group="O"),
            product(barcode="C", selling_price=Decimal("40"), multi_buy_group="O"),
            product(barcode="D", selling_price=Decimal("10"), multi_buy_group="O"),
        ]
        engine = self.open_with(products)
        for code in ("A", "B", "C", "D"):
            engine.scan_piece("B-1", code, datetime(2026, 1, 1, 10))
        bill = engine.finalise("B-1")
        self.assertEqual(bill.lines[1].discounts["MULTI_BUY"], Decimal("20"))
        self.assertNotIn("MULTI_BUY", bill.lines[3].discounts)

    def test_BR_06_earlier_item_offer_excludes_member_price(self):
        item = product(selling_price=Decimal("100"), member_price=Decimal("50"), member_pricing=True, multi_buy_group="O")
        engine = self.open_with([item], member_id="M-1")
        engine.scan_piece("B-1", "P-1", datetime(2026, 1, 1, 10), quantity=3)
        bill = engine.finalise("B-1")
        self.assertEqual(bill.lines[0].base_amount, Decimal("300.00"))
        self.assertEqual(bill.lines[0].discounts["MULTI_BUY"], Decimal("100"))

    def test_BR_10_member_price_replaces_selling_price_and_caps_at_mrp(self):
        item = product(selling_price=Decimal("80"), mrp=Decimal("100"), member_price=Decimal("120"), member_pricing=True)
        engine = self.open_with([item], member_id="M-1")
        engine.scan_piece("B-1", "P-1", datetime(2026, 1, 1, 10))
        bill = engine.finalise("B-1")
        self.assertEqual(bill.lines[0].base_amount, Decimal("100.00"))

    def test_BR_11_percentage_coupon_caps_at_200_and_fixed_coupon_gate(self):
        engine = self.open_with([product(selling_price=Decimal("1000"), mrp=Decimal("2000"))])
        engine.scan_piece("B-1", "P-1", datetime(2026, 1, 1, 10))
        engine.apply_coupon("B-1", "PERCENT", "50")
        bill = engine.finalise("B-1")
        self.assertEqual(bill.bill_discounts["COUPON"], Decimal("200.00"))

        engine = self.open_with([product()])
        engine.scan_piece("B-1", "P-1", datetime(2026, 1, 1, 10))
        engine.apply_coupon("B-1", "FIXED", "50")
        with self.assertRaisesRegex(ValidationError, "3x"):
            engine.finalise("B-1")

    def test_BR_11_rejects_second_coupon(self):
        engine = self.open_with([product()])
        engine.apply_coupon("B-1", "PERCENT", "10")
        with self.assertRaisesRegex(ValidationError, "one coupon"):
            engine.apply_coupon("B-1", "FIXED", "10")

    def test_BR_12_applies_threshold_after_coupon_and_allocates_exactly(self):
        products = [
            product(barcode="A", selling_price=Decimal("1200"), mrp=Decimal("1200"), gst_rate=Decimal("5")),
            product(barcode="B", selling_price=Decimal("900"), mrp=Decimal("900"), gst_rate=Decimal("18")),
        ]
        engine = self.open_with(products)
        engine.scan_piece("B-1", "A", datetime(2026, 1, 1, 10))
        engine.scan_piece("B-1", "B", datetime(2026, 1, 1, 10))
        engine.apply_coupon("B-1", "FIXED", "50")
        bill = engine.finalise("B-1")
        self.assertEqual(bill.bill_discounts["COUPON"], Decimal("50.00"))
        self.assertEqual(bill.bill_discounts["BILL_THRESHOLD"], Decimal("100.00"))
        self.assertEqual(sum(line.discounts["BILL_THRESHOLD"] for line in bill.active_lines), Decimal("100.00"))
        self.assertEqual(bill.gst_by_rate[Decimal("5")], Decimal("55.71"))
        self.assertEqual(bill.gst_by_rate[Decimal("18")], Decimal("150.43"))

    def test_BR_12_uses_highest_non_cumulative_tier(self):
        engine = self.open_with([product(selling_price=Decimal("5000"), mrp=Decimal("5000"))])
        engine.scan_piece("B-1", "P-1", datetime(2026, 1, 1, 10))
        self.assertEqual(engine.finalise("B-1").bill_discounts["BILL_THRESHOLD"], Decimal("300.00"))

    def test_edge_subtotal_exactly_2000_after_coupon_gets_100_discount(self):
        engine = self.open_with([product(selling_price=Decimal("2100"), mrp=Decimal("2100"))])
        engine.scan_piece("B-1", "P-1", datetime(2026, 1, 1, 10))
        engine.apply_coupon("B-1", "FIXED", "100")
        bill = engine.finalise("B-1")
        self.assertEqual(bill.bill_discounts["BILL_THRESHOLD"], Decimal("100.00"))

    def test_BR_13_one_hundred_points_on_hundred_rupee_bill_hits_cap(self):
        engine = self.open_with([product(selling_price=Decimal("100"))], member_id="M-1")
        engine.scan_piece("B-1", "P-1", datetime(2026, 1, 1, 10))
        engine.redeem_points("B-1", 100, datetime(2026, 1, 1, 10))
        with self.assertRaisesRegex(ValidationError, "20%"):
            engine.finalise("B-1")


if __name__ == "__main__":
    unittest.main()
