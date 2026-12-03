from decimal import Decimal as D

import pytest

from app.domain.enums import DeliveryType, OrderStatus, PaymentMethod
from app.domain.errors import ValidationError
from app.domain.geo import GeoPoint
from app.domain.orders.builder import OrderBuilder
from app.domain.pricing import BasePriceCalculator

PRICE = BasePriceCalculator([(D(100), 2)]).calculate()


def builder():
    return (
        OrderBuilder()
        .for_client(1)
        .from_restaurant(2)
        .add_item(10, "Піца", D(100), 2)
        .with_delivery(DeliveryType.STANDARD, "Львів", GeoPoint(49.8, 24.0))
        .paid_by(PaymentMethod.CASH)
        .priced(PRICE, eta_minutes=30)
    )


def test_builds_cash_order():
    order = builder().build()
    assert order.status is OrderStatus.NEW
    assert order.total == D("200.00")
    assert order.items[0].quantity == 2
    assert order.id is None and order.events == []


def test_online_order_awaits_payment():
    assert builder().paid_by(PaymentMethod.ONLINE).build().status is OrderStatus.AWAITING_PAYMENT


def test_pickup_drops_the_address():
    order = builder().with_delivery(DeliveryType.PICKUP, "Львів", GeoPoint(49.8, 24.0)).build()
    assert order.address_text is None and order.address_point is None


@pytest.mark.parametrize("address,point", [(None, GeoPoint(1, 1)), ("Львів", None), ("", GeoPoint(1, 1))])
def test_delivery_requires_address(address, point):
    with pytest.raises(ValidationError):
        builder().with_delivery(DeliveryType.EXPRESS, address, point).build()


def test_requires_items():
    with pytest.raises(ValidationError):
        OrderBuilder().for_client(1).from_restaurant(2).build()


def test_requires_price():
    with pytest.raises(ValidationError):
        (
            OrderBuilder()
            .for_client(1)
            .from_restaurant(2)
            .add_item(10, "Піца", D(100), 1)
            .with_delivery(DeliveryType.PICKUP, None, None)
            .paid_by(PaymentMethod.CASH)
            .build()
        )


def test_price_must_match_items():
    with pytest.raises(ValidationError):
        builder().add_item(11, "Суп", D(50), 1).build()


def test_builder_does_not_share_items_between_orders():
    b = builder()
    first = b.build()
    first.items.append("змінено")
    assert len(b.build().items) == 1
