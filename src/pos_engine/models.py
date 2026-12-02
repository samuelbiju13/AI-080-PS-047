from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import Enum


class Unit(str, Enum):
    PIECE = "PIECE"
    KG = "KG"


class BillState(str, Enum):
    OPEN = "OPEN"
    PAID = "PAID"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True)
class Product:
    barcode: str
    name: str
    mrp: Decimal
    selling_price: Decimal
    gst_rate: Decimal
    unit: Unit
    category: str
    tare_kg: Decimal = Decimal("0")
    member_price: Decimal | None = None
    multi_buy_group: str | None = None
    member_pricing: bool = False


@dataclass
class BillLine:
    line_id: int
    product: Product
    quantity: Decimal
    scanned_at: datetime
    net_weight_kg: Decimal | None = None
    unit_price: Decimal = Decimal("0")
    base_amount: Decimal = Decimal("0")
    discounts: dict[str, Decimal] = field(default_factory=dict)
    item_offer_consumed_quantity: Decimal = Decimal("0")
    voided: bool = False

    @property
    def active(self) -> bool:
        return not self.voided

    @property
    def discount_total(self) -> Decimal:
        return sum(self.discounts.values(), Decimal("0"))

    @property
    def taxable_amount(self) -> Decimal:
        return self.base_amount - self.discount_total


@dataclass
class Bill:
    bill_id: str
    opened_at: datetime
    member_id: str | None = None
    state: BillState = BillState.OPEN
    lines: list[BillLine] = field(default_factory=list)
    bill_discounts: dict[str, Decimal] = field(default_factory=dict)
    gst_by_rate: dict[Decimal, Decimal] = field(default_factory=dict)
    total: Decimal | None = None
    paid_at: datetime | None = None
    requested_redemption_points: int = 0
    redeemed_points: int = 0
    pending_loyalty_points: int = 0
    multi_buy_groups: list[list[int]] = field(default_factory=list)
    coupon_kind: str | None = None
    coupon_value: Decimal | None = None

    @property
    def active_lines(self) -> list[BillLine]:
        return [line for line in self.lines if line.active]


@dataclass
class PendingLoyaltyCredit:
    source_bill_id: str
    points: int
    available_at: datetime


@dataclass
class LoyaltyAccount:
    member_id: str
    available_points: int = 0
    pending_credits: list[PendingLoyaltyCredit] = field(default_factory=list)
    total_redeemed_points: int = 0


@dataclass(frozen=True)
class ReturnLine:
    original_line_id: int
    quantity: Decimal
    refund_amount: Decimal


@dataclass
class ReturnNote:
    return_id: str
    original_bill_id: str
    created_at: datetime
    lines: list[ReturnLine]
    group_break_adjustment: Decimal
    refund_total: Decimal
