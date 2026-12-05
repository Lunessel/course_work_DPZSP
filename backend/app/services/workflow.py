"""Order lifecycle use case: who may do what, then the State object decides if it is allowed now."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import OrderStatus, Role
from app.domain.errors import ForbiddenError, NotFoundError
from app.domain.geo import GeoPoint
from app.domain.orders.entities import Order
from app.domain.orders.states import OrderAction
from app.domain.payments import payment_creator_for
from app.domain.routing import Route, RouteProvider
from app.infrastructure.models import OrderRow, PaymentRow, RestaurantRow, UserRow
from app.infrastructure.osrm import OsrmWithFallback
from app.infrastructure.repositories import OrderRepository
from app.infrastructure.unit_of_work import unit_of_work
from app.services.dispatch import dispatch_lock
from app.services.observers import build_publisher

ROLE_ACTIONS: dict[Role, frozenset[OrderAction]] = {
    Role.CLIENT: frozenset({OrderAction.CANCEL}),
    Role.MANAGER: frozenset(
        {
            OrderAction.ACCEPT,
            OrderAction.REJECT,
            OrderAction.PREPARE,
            OrderAction.MARK_READY,
            OrderAction.HAND_OVER,
        }
    ),
    Role.COURIER: frozenset({OrderAction.PICK_UP, OrderAction.DELIVER}),
}


def apply_payment_effects(session: Session, order: Order) -> None:
    """Cancelling returns money that was taken; completing settles cash."""
    if order.status not in (OrderStatus.CANCELLED, OrderStatus.COMPLETED):
        return
    payment = session.scalar(select(PaymentRow).where(PaymentRow.order_id == order.id))
    creator = payment_creator_for(order.payment_method)
    if order.status is OrderStatus.CANCELLED:
        payment.status = creator.refund(payment.status)
    else:
        payment.status = creator.settle(payment.status)


def default_route_provider() -> RouteProvider:
    return OsrmWithFallback()


class OrderWorkflowService:
    def __init__(self, session: Session, routes: RouteProvider | None = None):
        self.session = session
        self.orders = OrderRepository(session)
        self.routes = routes or default_route_provider()

    def perform(self, user: UserRow, order_id: int, action: OrderAction) -> Order:
        role = Role(user.role)
        if action not in ROLE_ACTIONS.get(role, frozenset()):
            raise ForbiddenError("Ця дія недоступна для вашої ролі")
        # The route comes from the network, so it is fetched before any lock is taken.
        route = self._route_for_pick_up(user, order_id) if action is OrderAction.PICK_UP else None
        with unit_of_work(self.session):
            dispatch_lock(self.session)
            order = self.orders.get(order_id, for_update=True)
            if not self._can_see(user, role, order):
                raise NotFoundError("Замовлення не знайдено")
            order.perform(action)
            if route is not None:
                order.route = list(route.points)
                order.route_approximate = route.approximate
                order.route_duration_s = route.duration_s
            apply_payment_effects(self.session, order)
            self.orders.save(order)
            build_publisher(self.session, user.id).publish_all(order.pull_events())
        return order

    def _can_see(self, user: UserRow, role: Role, order: Order) -> bool:
        if role is Role.CLIENT:
            return order.client_id == user.id
        if role is Role.COURIER:
            return order.courier_id == user.id
        # Managers never see unpaid online orders: for them those do not exist yet.
        manager_id = self.session.scalar(
            select(RestaurantRow.manager_id).where(RestaurantRow.id == order.restaurant_id)
        )
        return manager_id == user.id and order.status is not OrderStatus.AWAITING_PAYMENT

    def _route_for_pick_up(self, user: UserRow, order_id: int) -> Route | None:
        """Restaurant -> client route, built only for the courier's own order.

        Anything wrong (someone else's order, no address) is left to the main
        transaction, which reports it properly.
        """
        row = self.session.execute(
            select(OrderRow.courier_id, OrderRow.address_lat, OrderRow.address_lng, RestaurantRow.lat, RestaurantRow.lng)
            .join(RestaurantRow, RestaurantRow.id == OrderRow.restaurant_id)
            .where(OrderRow.id == order_id)
        ).first()
        self.session.rollback()  # end the read transaction: no connection waits on the network call
        if row is None or row.courier_id != user.id or row.address_lat is None:
            return None
        restaurant = GeoPoint(row.lat, row.lng)
        return self.routes.build(restaurant, GeoPoint(row.address_lat, row.address_lng))
