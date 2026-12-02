from datetime import datetime
from decimal import Decimal
import unittest

from pos_engine.catalog import ProductCatalog, ValidationError
from pos_engine.engine import PosEngine
from pos_engine.models import Product, Unit


def product(**changes):
    values = dict(barcode="100", name="Apple", mrp=Decimal("100"), selling_price=Decimal("90"), gst_rate=Decimal("5"), unit=Unit.PIECE, category="GROCERY")
    values.update(changes)
    return Product(**values)


class CoreFlowTests(unittest.TestCase):
    def setUp(self):
        self.engine = PosEngine(ProductCatalog([product(), product(barcode="200", name="Banana", unit=Unit.KG, selling_price=Decimal("80"), mrp=Decimal("90"), tare_kg=Decimal("0.010"), gst_rate=Decimal("0"))]))

    def test_BR_03_accepts_exact_minimum_weight(self):
        self.engine.open_bill("B-1", datetime(2026, 1, 1, 10))
        line = self.engine.scan_weighed("B-1", "200", datetime(2026, 1, 1, 10), "0.015")
        self.assertEqual(line.net_weight_kg, Decimal("0.005"))
        self.assertEqual(line.base_amount, Decimal("0.40"))

    def test_BR_03_rejects_weight_below_minimum(self):
        self.engine.open_bill("B-1", datetime(2026, 1, 1, 10))
        with self.assertRaisesRegex(ValidationError, "BR-03"):
            self.engine.scan_weighed("B-1", "200", datetime(2026, 1, 1, 10), "0.014")

    def test_BR_05_caps_selling_price_at_mrp(self):
        engine = PosEngine(ProductCatalog([product(selling_price=Decimal("110"), mrp=Decimal("100"))]))
        engine.open_bill("B-1", datetime(2026, 1, 1, 10))
        self.assertEqual(engine.scan_piece("B-1", "100", datetime(2026, 1, 1, 10)).base_amount, Decimal("100.00"))

    def test_BR_07_makes_cheapest_in_trio_free(self):
        products = [product(barcode="A", selling_price=Decimal("30"), multi_buy_group="OFFER"), product(barcode="B", selling_price=Decimal("20"), multi_buy_group="OFFER"), product(barcode="C", selling_price=Decimal("40"), multi_buy_group="OFFER")]
        engine = PosEngine(ProductCatalog(products)); engine.open_bill("B-1", datetime(2026, 1, 1, 10))
        for code in ("A", "B", "C"): engine.scan_piece("B-1", code, datetime(2026, 1, 1, 10))
        bill = engine.finalise("B-1")
        self.assertEqual(bill.lines[1].discounts["MULTI_BUY"], Decimal("20"))

    def test_BR_09_applies_at_exactly_2000(self):
        engine = PosEngine(ProductCatalog([product(category="FRESH", selling_price=Decimal("90"))]))
        engine.open_bill("B-1", datetime(2026, 1, 1, 20))
        engine.scan_piece("B-1", "100", datetime(2026, 1, 1, 20))
        bill = engine.finalise("B-1")
        self.assertEqual(bill.lines[0].discounts["EVENING_CLEARANCE"], Decimal("9.00"))

    def test_BR_14_rounds_gst_per_rate_group(self):
        engine = PosEngine(ProductCatalog([product(selling_price=Decimal("10.01"), mrp=Decimal("20")), product(barcode="101", selling_price=Decimal("10.01"), mrp=Decimal("20"))]))
        engine.open_bill("B-1", datetime(2026, 1, 1, 10))
        engine.scan_piece("B-1", "100", datetime(2026, 1, 1, 10)); engine.scan_piece("B-1", "101", datetime(2026, 1, 1, 10))
        bill = engine.finalise("B-1")
        self.assertEqual(bill.gst_by_rate[Decimal("5")], Decimal("1.00"))

    def test_BR_19_cannot_void_after_payment(self):
        self.engine.open_bill("B-1", datetime(2026, 1, 1, 10)); self.engine.scan_piece("B-1", "100", datetime(2026, 1, 1, 10)); self.engine.finalise("B-1")
        with self.assertRaisesRegex(ValidationError, "BR-19"):
            self.engine.void_line("B-1", 1)


if __name__ == "__main__":
    unittest.main()
