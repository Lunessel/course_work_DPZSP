"""Delivery options (GoF Strategy).

Each delivery type is an interchangeable algorithm with the same interface:
checkout asks a strategy for the fee and time and does not care which one it got.
A new option (for example, "night delivery") is a new class, not a new `if`.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from math import ceil
from typing import NamedTuple

from app.domain.enums import DeliveryType
from app.domain.money import money


@dataclass(frozen=True)
class DeliveryTariff:
    base_fee: Decimal
    per_km: Decimal
    express_factor: Decimal
    minutes_per_km: float
    express_time_factor: float


class DeliveryQuote(NamedTuple):
    fee: Decimal
    minutes: int


def travel_minutes(tariff: DeliveryTariff, km: float) -> int:
    return ceil(km * tariff.minutes_per_km)


class DeliveryStrategy(ABC):
    def __init__(self, tariff: DeliveryTariff):
        self.tariff = tariff

    @abstractmethod
    def quote(self, km: float, prep_minutes: int) -> DeliveryQuote: ...


class StandardDelivery(DeliveryStrategy):
    def quote(self, km: float, prep_minutes: int) -> DeliveryQuote:
        distance = Decimal(str(round(km, 2)))
        fee = money(self.tariff.base_fee + self.tariff.per_km * distance)
        return DeliveryQuote(fee, prep_minutes + travel_minutes(self.tariff, km))


class ExpressDelivery(DeliveryStrategy):
    def quote(self, km: float, prep_minutes: int) -> DeliveryQuote:
        standard = StandardDelivery(self.tariff).quote(km, prep_minutes)
        travel = ceil(km * self.tariff.minutes_per_km * self.tariff.express_time_factor)
        return DeliveryQuote(money(standard.fee * self.tariff.express_factor), prep_minutes + travel)


class PickupDelivery(DeliveryStrategy):
    def quote(self, km: float, prep_minutes: int) -> DeliveryQuote:
        return DeliveryQuote(money(0), prep_minutes)


_STRATEGIES: dict[DeliveryType, type[DeliveryStrategy]] = {
    DeliveryType.STANDARD: StandardDelivery,
    DeliveryType.EXPRESS: ExpressDelivery,
    DeliveryType.PICKUP: PickupDelivery,
}


def delivery_strategy_for(kind: DeliveryType, tariff: DeliveryTariff) -> DeliveryStrategy:
    return _STRATEGIES[kind](tariff)
