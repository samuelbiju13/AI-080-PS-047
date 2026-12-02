"""Decimal helpers. Floating point must never be used for financial values."""

from decimal import Decimal, ROUND_HALF_UP

PAISA = Decimal("0.01")
KILOGRAM = Decimal("0.001")


def decimal(value: object) -> Decimal:
    return Decimal(str(value))


def rupees(value: Decimal) -> Decimal:
    return value.quantize(PAISA, rounding=ROUND_HALF_UP)


def kilograms(value: Decimal) -> Decimal:
    return value.quantize(KILOGRAM, rounding=ROUND_HALF_UP)
