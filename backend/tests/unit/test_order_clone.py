from datetime import UTC, datetime
from decimal import Decimal

from app.domain.enums import DeliveryType, OrderStatus, PaymentMethod
from app.domain.geo import GeoPoint
from app.domain.orders.entities import OrderItem
from app.domain.orders.states import OrderAction
from app.domain.pricing import BasePriceCalculator
from tests.unit.helpers import order_with


def completed_delivery():
    order = order_with(OrderStatus.READY, DeliveryType.STANDARD, courier_id=7)
    order.route = [GeoPoint(1, 1), GeoPoint(2, 2)]
    order.perform(OrderAction.PICK_UP)
    order.perform(OrderAction.DELIVER)
    order.id, order.idempotency_key = 5, "k"
    return order


def test_clone_is_independent_draft():
    original = completed_delivery()
    copy = original.clone()
    assert (copy.id, copy.courier_id, copy.idempotency_key, copy.completed_at, copy.route) == (None,) * 5
    assert copy.delivering_started_at is None
    assert copy.items == original.items and copy.items is not original.items
    assert copy.events == [] and original.events != []
    assert copy.status is OrderStatus.NEW and copy.created_at >= original.created_at
    assert (copy.client_id, copy.restaurant_id, copy.delivery_type, copy.payment_method, copy.address_text) == (
        original.client_id,
        original.restaurant_id,
        original.delivery_type,
        original.payment_method,
        original.address_text,
    )
    assert copy.address_point == original.address_point


def test_online_clone_waits_for_payment():
    original = order_with(OrderStatus.CANCELLED, payment_method=PaymentMethod.ONLINE)
    assert original.clone().status is OrderStatus.AWAITING_PAYMENT


def test_changing_the_copy_leaves_original_alone():
    original = completed_delivery()
    copy = original.clone()
    copy.items.append(OrderItem(11, "Салат", Decimal("90"), 1))
    assert len(original.items) == 1


def test_reprice_replaces_items_price_and_time():
    copy = completed_delivery().clone()
    items = [OrderItem(10, "Піца", Decimal("120"), 2)]
    price = BasePriceCalculator([(Decimal("120"), 2)]).calculate()
    copy.reprice(items, price, 42)
    assert copy.total == Decimal("240.00") and copy.eta_minutes == 42 and copy.items == items
    assert copy.created_at <= datetime.now(UTC)
