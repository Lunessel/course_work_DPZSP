"""Converts between ORM rows and domain objects, so the domain never sees SQLAlchemy."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import DeliveryType, OrderStatus, PaymentMethod, PaymentStatus
from app.domain.errors import NotFoundError
from app.domain.geo import GeoPoint
from app.domain.orders.entities import Order, OrderItem
from app.domain.pricing import LineKind, PriceBreakdown, PriceLine
from app.infrastructure.models import OrderItemRow, OrderRow, PaymentRow


def _lines_to_json(price: PriceBreakdown) -> list[dict]:
    return [{"kind": l.kind.value, "label": l.label, "amount": str(l.amount)} for l in price.lines]


def _lines_from_json(lines: list[dict]) -> PriceBreakdown:
    return PriceBreakdown(
        tuple(PriceLine(LineKind(l["kind"]), l["label"], Decimal(l["amount"])) for l in lines)
    )


def _route_to_json(route: list[GeoPoint] | None) -> list | None:
    return None if route is None else [[p.lat, p.lng] for p in route]


class OrderRepository:
    def __init__(self, session: Session):
        self.session = session

    def get(self, order_id: int, for_update: bool = False) -> Order:
        query = select(OrderRow).where(OrderRow.id == order_id)
        if for_update:
            # populate_existing: otherwise the session could return a row it loaded earlier.
            query = query.with_for_update(of=OrderRow).execution_options(populate_existing=True)
        row = self.session.scalar(query)
        if row is None:
            raise NotFoundError("Замовлення не знайдено")
        return self.to_domain(row)

    def find_by_key(self, client_id: int, key: str) -> Order | None:
        row = self.session.scalar(
            select(OrderRow).where(OrderRow.client_id == client_id, OrderRow.idempotency_key == key)
        )
        return None if row is None else self.to_domain(row)

    def add(self, order: Order) -> Order:
        row = OrderRow(
            client_id=order.client_id,
            restaurant_id=order.restaurant_id,
            items=[
                OrderItemRow(dish_id=i.dish_id, name=i.name, unit_price=i.unit_price, quantity=i.quantity)
                for i in order.items
            ],
            payment=PaymentRow(
                method=order.payment_method, status=PaymentStatus.PENDING, amount=order.total
            ),
            idempotency_key=order.idempotency_key,
            eta_minutes=order.eta_minutes,
        )
        self._copy_state(order, row)
        self.session.add(row)
        self.session.flush()
        order.id = row.id
        order.created_at = row.created_at
        return order

    def save(self, order: Order) -> None:
        row = self.session.get(OrderRow, order.id)
        self._copy_state(order, row)
        self.session.flush()

    @staticmethod
    def _copy_state(order: Order, row: OrderRow) -> None:
        row.status = order.status
        row.delivery_type = order.delivery_type
        row.payment_method = order.payment_method
        row.courier_id = order.courier_id
        row.address_text = order.address_text
        row.address_lat = order.address_point.lat if order.address_point else None
        row.address_lng = order.address_point.lng if order.address_point else None
        row.price_lines = _lines_to_json(order.price)
        row.food_total = order.price.food_total
        row.bonus_spent = order.price.bonus_spent
        row.total = order.total
        row.eta_minutes = order.eta_minutes
        row.route = _route_to_json(order.route)
        row.route_approximate = order.route_approximate
        row.route_duration_s = order.route_duration_s
        row.delivering_started_at = order.delivering_started_at
        row.completed_at = order.completed_at

    @staticmethod
    def to_domain(row: OrderRow) -> Order:
        point = None
        if row.address_lat is not None and row.address_lng is not None:
            point = GeoPoint(row.address_lat, row.address_lng)
        return Order(
            id=row.id,
            client_id=row.client_id,
            restaurant_id=row.restaurant_id,
            items=[OrderItem(i.dish_id, i.name, i.unit_price, i.quantity) for i in row.items],
            delivery_type=DeliveryType(row.delivery_type),
            payment_method=PaymentMethod(row.payment_method),
            price=_lines_from_json(row.price_lines),
            eta_minutes=row.eta_minutes,
            status=OrderStatus(row.status),
            address_text=row.address_text,
            address_point=point,
            courier_id=row.courier_id,
            route=None if row.route is None else [GeoPoint(lat, lng) for lat, lng in row.route],
            route_approximate=row.route_approximate,
            route_duration_s=row.route_duration_s,
            delivering_started_at=row.delivering_started_at,
            completed_at=row.completed_at,
            created_at=row.created_at,
            idempotency_key=row.idempotency_key,
        )
