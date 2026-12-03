from decimal import Decimal

from app.domain.enums import DeliveryType, OrderStatus, PaymentMethod
from app.domain.geo import GeoPoint
from app.domain.orders.entities import Order, OrderItem
from app.domain.pricing import BasePriceCalculator


def order_with(
    status: OrderStatus,
    delivery_type: DeliveryType = DeliveryType.STANDARD,
    courier_id: int | None = None,
    payment_method: PaymentMethod = PaymentMethod.CASH,
) -> Order:
    """A minimal valid order in the given state, for unit tests."""
    return Order(
        client_id=1,
        restaurant_id=2,
        items=[OrderItem(10, "Піца", Decimal("100"), 1)],
        delivery_type=delivery_type,
        payment_method=payment_method,
        price=BasePriceCalculator([(Decimal("100"), 1)]).calculate(),
        eta_minutes=30,
        status=status,
        address_text=None if delivery_type is DeliveryType.PICKUP else "Львів",
        address_point=None if delivery_type is DeliveryType.PICKUP else GeoPoint(49.84, 24.03),
        courier_id=courier_id,
    )
