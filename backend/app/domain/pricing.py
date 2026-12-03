"""Order price (GoF Decorator).

`BasePriceCalculator` prices the dishes. Each decorator wraps another calculator,
asks it for its breakdown and adds one line on top: a discount, bonus points,
the delivery fee or the premium card benefit. The chain is assembled at runtime,
so any combination works without a subclass per combination, and the receipt
shows every step.

Not to be confused with Python's `@decorator` syntax: this is the class-based
GoF pattern, where objects wrap objects with the same interface.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from app.domain.money import money


class LineKind(StrEnum):
    ITEMS = "items"
    DISCOUNT = "discount"
    BONUS = "bonus"
    DELIVERY = "delivery"
    PREMIUM = "premium"


@dataclass(frozen=True)
class PriceLine:
    kind: LineKind
    label: str
    amount: Decimal


@dataclass(frozen=True)
class PriceBreakdown:
    lines: tuple[PriceLine, ...] = ()

    def amount(self, *kinds: LineKind) -> Decimal:
        return sum((line.amount for line in self.lines if line.kind in kinds), Decimal("0.00"))

    @property
    def food_total(self) -> Decimal:
        return self.amount(LineKind.ITEMS, LineKind.DISCOUNT, LineKind.BONUS)

    @property
    def bonus_spent(self) -> int:
        return int(-self.amount(LineKind.BONUS))

    @property
    def total(self) -> Decimal:
        return sum((line.amount for line in self.lines), Decimal("0.00"))

    def plus(self, kind: LineKind, label: str, amount: Decimal) -> "PriceBreakdown":
        amount = money(amount)
        if amount == 0:
            return self
        return PriceBreakdown((*self.lines, PriceLine(kind, label, amount)))


class PriceCalculator(ABC):
    @abstractmethod
    def calculate(self) -> PriceBreakdown: ...


class BasePriceCalculator(PriceCalculator):
    def __init__(self, items: list[tuple[Decimal, int]]):
        self._items = items

    def calculate(self) -> PriceBreakdown:
        total = sum((price * quantity for price, quantity in self._items), Decimal(0))
        return PriceBreakdown().plus(LineKind.ITEMS, "Страви", total)


class PriceDecorator(PriceCalculator):
    def __init__(self, inner: PriceCalculator):
        self._inner = inner

    def calculate(self) -> PriceBreakdown:
        return self._inner.calculate()


class LoyaltyDiscountDecorator(PriceDecorator):
    def __init__(self, inner: PriceCalculator, percent: Decimal):
        super().__init__(inner)
        self._percent = percent

    def calculate(self) -> PriceBreakdown:
        breakdown = super().calculate()
        discount = money(breakdown.food_total * self._percent / 100)
        return breakdown.plus(
            LineKind.DISCOUNT, f"Знижка постійного клієнта {self._percent.normalize()}%", -discount
        )


class BonusDecorator(PriceDecorator):
    def __init__(self, inner: PriceCalculator, requested: int, max_share: Decimal):
        super().__init__(inner)
        self._requested = requested
        self._max_share = max_share

    def calculate(self) -> PriceBreakdown:
        breakdown = super().calculate()
        points = min(self._requested, int(breakdown.food_total * self._max_share))
        return breakdown.plus(LineKind.BONUS, "Бонуси", -Decimal(points))


class DeliveryFeeDecorator(PriceDecorator):
    def __init__(self, inner: PriceCalculator, fee: Decimal):
        super().__init__(inner)
        self._fee = fee

    def calculate(self) -> PriceBreakdown:
        return super().calculate().plus(LineKind.DELIVERY, "Доставка", self._fee)


class PremiumDeliveryDecorator(PriceDecorator):
    """Premium card: standard delivery is free, express costs only the difference."""

    def __init__(self, inner: PriceCalculator, standard_fee: Decimal):
        super().__init__(inner)
        self._standard_fee = standard_fee

    def calculate(self) -> PriceBreakdown:
        breakdown = super().calculate()
        benefit = min(self._standard_fee, breakdown.amount(LineKind.DELIVERY))
        return breakdown.plus(LineKind.PREMIUM, "Преміум-картка", -benefit)
