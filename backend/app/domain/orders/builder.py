"""Order creation (GoF Builder).

An order has many parts that are collected step by step: client, restaurant,
dishes, delivery, payment and the calculated price. The builder gathers them
with readable chained calls and `build()` checks that the parts fit together
before an `Order` exists, so an invalid order is never created.
"""

from decimal import Decimal

from app.domain.enums import DeliveryType, PaymentMethod
from app.domain.errors import ValidationError
from app.domain.geo import GeoPoint
from app.domain.money import money
from app.domain.orders.entities import Order, OrderItem, initial_status
from app.domain.pricing import LineKind, PriceBreakdown


class OrderBuilder:
    def __init__(self) -> None:
        self._client_id: int | None = None
        self._restaurant_id: int | None = None
        self._items: list[OrderItem] = []
        self._delivery: DeliveryType | None = None
        self._address: str | None = None
        self._point: GeoPoint | None = None
        self._payment: PaymentMethod | None = None
        self._price: PriceBreakdown | None = None
        self._eta: int | None = None

    def for_client(self, client_id: int) -> "OrderBuilder":
        self._client_id = client_id
        return self

    def from_restaurant(self, restaurant_id: int) -> "OrderBuilder":
        self._restaurant_id = restaurant_id
        return self

    def add_item(self, dish_id: int, name: str, unit_price: Decimal, quantity: int) -> "OrderBuilder":
        self._items.append(OrderItem(dish_id, name, unit_price, quantity))
        return self

    def with_delivery(
        self, kind: DeliveryType, address: str | None, point: GeoPoint | None
    ) -> "OrderBuilder":
        self._delivery, self._address, self._point = kind, address, point
        return self

    def paid_by(self, method: PaymentMethod) -> "OrderBuilder":
        self._payment = method
        return self

    def priced(self, price: PriceBreakdown, eta_minutes: int) -> "OrderBuilder":
        self._price, self._eta = price, eta_minutes
        return self

    def build(self) -> Order:
        if self._client_id is None or self._restaurant_id is None:
            raise ValidationError("Не вказано клієнта або заклад")
        if not self._items:
            raise ValidationError("Кошик порожній")
        if self._delivery is None or self._payment is None:
            raise ValidationError("Оберіть доставку та оплату")
        is_pickup = self._delivery is DeliveryType.PICKUP
        if not is_pickup and (not self._address or self._point is None):
            raise ValidationError("Вкажіть адресу доставки", code="address_required")
        if self._price is None or self._eta is None:
            raise ValidationError("Замовлення не розраховано")
        expected = money(sum(i.unit_price * i.quantity for i in self._items))
        if self._price.amount(LineKind.ITEMS) != expected:
            raise ValidationError("Розрахунок не відповідає складу замовлення")

        return Order(
            client_id=self._client_id,
            restaurant_id=self._restaurant_id,
            items=list(self._items),
            delivery_type=self._delivery,
            payment_method=self._payment,
            price=self._price,
            eta_minutes=self._eta,
            status=initial_status(self._payment),
            address_text=None if is_pickup else self._address,
            address_point=None if is_pickup else self._point,
        )
