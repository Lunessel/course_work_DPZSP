from decimal import Decimal as D

import pytest

from app.domain.delivery import (
    DeliveryTariff,
    ExpressDelivery,
    PickupDelivery,
    StandardDelivery,
    delivery_strategy_for,
)
from app.domain.enums import DeliveryType as T

TARIFF = DeliveryTariff(D(40), D(10), D("1.5"), 4, 0.6)


@pytest.mark.parametrize(
    "kind,fee,minutes",
    [(T.STANDARD, D("70.00"), 32), (T.EXPRESS, D("105.00"), 28), (T.PICKUP, D("0.00"), 20)],
)
def test_quote(kind, fee, minutes):
    quote = delivery_strategy_for(kind, TARIFF).quote(km=3, prep_minutes=20)
    assert (quote.fee, quote.minutes) == (fee, minutes)


def test_factory_returns_matching_strategy():
    assert isinstance(delivery_strategy_for(T.STANDARD, TARIFF), StandardDelivery)
    assert isinstance(delivery_strategy_for(T.EXPRESS, TARIFF), ExpressDelivery)
    assert isinstance(delivery_strategy_for(T.PICKUP, TARIFF), PickupDelivery)


def test_distance_is_rounded_to_ten_metres():
    assert StandardDelivery(TARIFF).quote(km=1.234, prep_minutes=0).fee == D("52.30")


def test_zero_distance_costs_base_fee():
    assert StandardDelivery(TARIFF).quote(km=0, prep_minutes=15) == (D("40.00"), 15)
