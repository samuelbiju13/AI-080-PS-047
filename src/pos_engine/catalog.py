from __future__ import annotations

import csv
from decimal import Decimal
from pathlib import Path

from .models import Product, Unit

ALLOWED_GST = {Decimal("0"), Decimal("5"), Decimal("12"), Decimal("18")}


class ValidationError(ValueError):
    """Raised when an input violates a documented business rule."""


class ProductCatalog:
    def __init__(self, products: list[Product]) -> None:
        for product in products:
            self._validate_product(product)
        self._products = {product.barcode: product for product in products}
        if len(self._products) != len(products):
            raise ValidationError("BR-01 duplicate barcode in product master")

    def get(self, barcode: str) -> Product:
        try:
            return self._products[barcode]
        except KeyError as error:
            raise ValidationError(f"BR-02 unknown barcode: {barcode}") from error

    @staticmethod
    def _validate_product(product: Product) -> None:
        if not product.barcode or product.mrp < 0 or product.selling_price < 0 or product.tare_kg < 0:
            raise ValidationError("BR-01 invalid product values")
        if product.gst_rate not in ALLOWED_GST:
            raise ValidationError("BR-01 invalid GST rate")
        if product.member_price is not None and product.member_price < 0:
            raise ValidationError("BR-01 invalid member price")

    @classmethod
    def from_csv(cls, path: str | Path) -> "ProductCatalog":
        products: list[Product] = []
        with open(path, newline="", encoding="utf-8") as source:
            for row_number, row in enumerate(csv.DictReader(source), start=2):
                try:
                    product = Product(
                        barcode=row["barcode"].strip(),
                        name=row["name"].strip(),
                        mrp=Decimal(row["mrp"]),
                        selling_price=Decimal(row["selling_price"]),
                        gst_rate=Decimal(row["gst_rate"]),
                        unit=Unit(row["unit"].strip().upper()),
                        category=row["category"].strip().upper(),
                        tare_kg=Decimal(row.get("tare_kg") or "0"),
                        member_price=(Decimal(row["member_price"]) if row.get("member_price") else None),
                        multi_buy_group=row.get("multi_buy_group") or None,
                        member_pricing=(row.get("member_pricing", "false").strip().lower() == "true"),
                    )
                except (KeyError, ValueError) as error:
                    raise ValidationError(f"BR-01 invalid master row {row_number}: {error}") from error
                products.append(product)
        return cls(products)
