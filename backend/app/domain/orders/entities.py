from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal

from app.domain.enums import DeliveryType, OrderStatus, PaymentMethod
from app.domain.geo import GeoPoint
from app.domain.orders.states import OrderAction, state_for
from app.domain.pricing import PriceBreakdown


@dataclass(frozen=True)
class OrderItem:
    """A dish as it was at the time of the order: later menu changes do not touch it."""

    dish_id: int
    name: str
    unit_price: Decimal
    quantity: int


@dataclass(frozen=True)
class OrderStatusChanged:
    order: "Order"
    previous: OrderStatus | None
    current: OrderStatus
    occurred_at: datetime


def initial_status(method: PaymentMethod) -> OrderStatus:
    return OrderStatus.AWAITING_PAYMENT if method is PaymentMethod.ONLINE else OrderStatus.NEW


@dataclass
class Order:
    client_id: int
    restaurant_id: int
    items: list[OrderItem]
    delivery_type: DeliveryType
    payment_method: PaymentMethod
    price: PriceBreakdown
    eta_minutes: int
    status: OrderStatus
    address_text: str | None = None
    address_point: GeoPoint | None = None
    id: int | None = None
    courier_id: int | None = None
    route: list[GeoPoint] | None = None
    route_approximate: bool = False
    route_duration_s: float | None = None
    delivering_started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    idempotency_key: str | None = None
    events: list[OrderStatusChanged] = field(default_factory=list, repr=False)

    @property
    def total(self) -> Decimal:
        return self.price.total

    @property
    def is_delivery(self) -> bool:
        return self.delivery_type is not DeliveryType.PICKUP

    def clone(self) -> "Order":
        """A new draft with the same restaurant, dishes, delivery and payment (GoF Prototype).

        Only what the client chose is copied. Identity, courier, route, timestamps
        and events belong to the original order and start empty; prices are
        recalculated by the caller through `reprice()`.
        """
        return Order(
            client_id=self.client_id,
            restaurant_id=self.restaurant_id,
            items=list(self.items),
            delivery_type=self.delivery_type,
            payment_method=self.payment_method,
            price=self.price,
            eta_minutes=self.eta_minutes,
            status=initial_status(self.payment_method),
            address_text=self.address_text,
            address_point=self.address_point,
        )

    def reprice(self, items: list[OrderItem], price: PriceBreakdown, eta_minutes: int) -> None:
        self.items, self.price, self.eta_minutes = list(items), price, eta_minutes

    def perform(self, action: OrderAction) -> None:
        """Applies an action; the current state decides whether it is allowed (GoF State)."""
        handler = getattr(state_for(self.status), action.value)
        self.change_status(handler(self))

    def change_status(self, status: OrderStatus) -> None:
        previous, self.status = self.status, status
        now = datetime.now(UTC)
        if status is OrderStatus.DELIVERING:
            self.delivering_started_at = now
        if status is OrderStatus.COMPLETED:
            self.completed_at = now
        self.events.append(OrderStatusChanged(self, previous, status, now))

    def record_created(self) -> None:
        self.events.append(OrderStatusChanged(self, None, self.status, self.created_at))

    def pull_events(self) -> list[OrderStatusChanged]:
        events, self.events = self.events, []
        return events
