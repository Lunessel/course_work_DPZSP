from dataclasses import dataclass
from decimal import Decimal
from math import ceil


@dataclass(frozen=True)
class DeliveryTariff:
    base_fee: Decimal
    per_km: Decimal
    express_factor: Decimal
    minutes_per_km: float
    express_time_factor: float


def travel_minutes(tariff: DeliveryTariff, km: float) -> int:
    return ceil(km * tariff.minutes_per_km)
