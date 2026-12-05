"""Courier dispatch: who carries which order.

Every change here runs under `dispatch_lock`, so an order and a courier can
never "miss" each other (an order accepted while the courier is just starting
the shift) and no courier gets two orders at once.
"""

from datetime import UTC, datetime

from sqlalchemy import exists, func, select, text
from sqlalchemy.orm import Session, aliased

from app.domain.couriers import CourierCandidate, assignment_strategy_for
from app.domain.enums import DeliveryType, OrderStatus
from app.domain.errors import ConflictError, NotFoundError, ValidationError
from app.domain.geo import GeoPoint
from app.domain.orders.entities import Order
from app.infrastructure.models import CourierProfileRow, OrderRow, RestaurantRow, UserRow
from app.infrastructure.unit_of_work import unit_of_work
from app.services.notify import push_order_update
from app.services.settings import load_settings

DISPATCH_LOCK_KEY = 4201

FINISHED = (OrderStatus.COMPLETED, OrderStatus.CANCELLED)
# A courier can be sent before the food is ready, but not once it is on the way.
WAITING_FOR_COURIER = (OrderStatus.ACCEPTED, OrderStatus.PREPARING, OrderStatus.READY)


def dispatch_lock(session: Session) -> None:
    """Serialises status changes and courier assignment.

    Take it FIRST in the transaction, before any row locks, so every use case
    locks in the same order and two of them cannot deadlock. It is released on
    commit or rollback.
    """
    session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": DISPATCH_LOCK_KEY})


def _busy(courier_id_column):
    return exists().where(OrderRow.courier_id == courier_id_column, OrderRow.status.not_in(FINISHED))


class DispatchService:
    """Callers must already hold `dispatch_lock`, except for the public use cases that take it."""

    def __init__(self, session: Session):
        self.session = session

    # --- use cases --------------------------------------------------------------

    def set_shift(self, user: UserRow, on_shift: bool, point: GeoPoint | None) -> CourierProfileRow:
        with unit_of_work(self.session):
            dispatch_lock(self.session)
            profile = self._profile(user.id)
            if on_shift:
                if point is None:
                    raise ValidationError("Вкажіть на карті, де ви починаєте зміну", code="point_required")
                profile.lat, profile.lng = point.lat, point.lng
                if not profile.on_shift:
                    profile.on_shift = True
                    profile.shift_started_at = datetime.now(UTC)
                self.session.flush()
                self.assign_waiting()
            else:
                if self.active_order_id(user.id) is not None:
                    raise ConflictError("Спершу завершіть поточну доставку", code="active_order")
                profile.on_shift = False
        return profile

    def reassign(self, order_id: int, courier_id: int) -> None:
        """Admin action: hands an order that is not on the way yet to another free courier."""
        with unit_of_work(self.session):
            dispatch_lock(self.session)
            row = self.session.scalar(
                select(OrderRow)
                .where(OrderRow.id == order_id)
                .with_for_update(of=OrderRow)
                .execution_options(populate_existing=True)
            )
            if row is None:
                raise NotFoundError("Замовлення не знайдено")
            if row.delivery_type is DeliveryType.PICKUP or row.status not in WAITING_FOR_COURIER:
                raise ConflictError("Це замовлення вже не можна передати іншому кур'єру", code="not_reassignable")
            if row.courier_id == courier_id:
                return
            if courier_id not in {c.id for c in self._candidates()}:
                raise ConflictError("Кур'єр не на зміні або вже має замовлення", code="courier_unavailable")
            previous = row.courier_id
            self._give(row, courier_id)
            if previous is not None:
                text = f"Замовлення №{row.id} передано іншому кур’єру"
                push_order_update(self.session, previous, row.id, row.status, text)
                self.assign_waiting()  # the released courier may take a waiting order

    # --- used by the order observer, under the caller's lock ---------------------

    def assign(self, order: Order) -> int | None:
        """Finds a courier for one order; it waits in the queue if nobody is free."""
        if not order.is_delivery or order.courier_id is not None or order.status not in WAITING_FOR_COURIER:
            return None
        row = self.session.get(OrderRow, order.id)
        courier_id = self._choose_for(row)
        if courier_id is not None:
            self._give(row, courier_id)
            order.courier_id = courier_id
        return courier_id

    def assign_waiting(self) -> None:
        """Gives the oldest waiting orders to free couriers, while there are both."""
        while True:
            row = self.session.scalar(
                select(OrderRow)
                .where(
                    OrderRow.courier_id.is_(None),
                    OrderRow.delivery_type != DeliveryType.PICKUP,
                    OrderRow.status.in_(WAITING_FOR_COURIER),
                )
                .order_by(OrderRow.created_at, OrderRow.id)
                .limit(1)
            )
            if row is None:
                return
            courier_id = self._choose_for(row)
            if courier_id is None:
                return
            self._give(row, courier_id)

    def release(self, order: Order) -> None:
        """A cancelled order frees its courier for the next one."""
        if order.courier_id is None:
            return
        self.session.get(OrderRow, order.id).courier_id = None
        order.courier_id = None
        self.session.flush()
        self.assign_waiting()

    def finish_delivery(self, order: Order) -> None:
        """After a delivery the courier stands at the client's address."""
        if order.courier_id is None:
            return
        profile = self._profile(order.courier_id)
        if order.address_point is not None:
            profile.lat, profile.lng = order.address_point.lat, order.address_point.lng
        self.session.flush()
        self.assign_waiting()

    def active_order_id(self, courier_id: int) -> int | None:
        return self.session.scalar(
            select(OrderRow.id).where(OrderRow.courier_id == courier_id, OrderRow.status.not_in(FINISHED))
        )

    def deliveries_in_shift(self, profile: CourierProfileRow) -> int:
        if profile.shift_started_at is None:
            return 0
        return self.session.scalar(
            select(func.count(OrderRow.id)).where(
                OrderRow.courier_id == profile.user_id,
                OrderRow.status == OrderStatus.COMPLETED,
                OrderRow.completed_at >= profile.shift_started_at,
            )
        )

    # --- internals ----------------------------------------------------------------

    def _choose_for(self, row: OrderRow) -> int | None:
        restaurant = self.session.get(RestaurantRow, row.restaurant_id)
        strategy = assignment_strategy_for(load_settings(self.session).assignment_algorithm)
        chosen = strategy.choose(self._candidates(), GeoPoint(restaurant.lat, restaurant.lng))
        return None if chosen is None else chosen.id

    def _candidates(self) -> list[CourierCandidate]:
        """Couriers on shift, with a known position and no unfinished order."""
        done = aliased(OrderRow)
        delivered = (
            select(func.count(done.id))
            .where(
                done.courier_id == CourierProfileRow.user_id,
                done.status == OrderStatus.COMPLETED,
                done.completed_at >= CourierProfileRow.shift_started_at,
            )
            .scalar_subquery()
        )
        query = (
            select(CourierProfileRow.user_id, CourierProfileRow.lat, CourierProfileRow.lng, delivered)
            .join(UserRow, UserRow.id == CourierProfileRow.user_id)
            .where(
                CourierProfileRow.on_shift.is_(True),
                CourierProfileRow.lat.is_not(None),
                CourierProfileRow.lng.is_not(None),
                UserRow.is_active.is_(True),
                ~_busy(CourierProfileRow.user_id),
            )
        )
        return [CourierCandidate(uid, GeoPoint(lat, lng), count) for uid, lat, lng, count in self.session.execute(query)]

    def _give(self, row: OrderRow, courier_id: int) -> None:
        row.courier_id = courier_id
        self.session.flush()
        push_order_update(self.session, courier_id, row.id, row.status, f"Вам призначено замовлення №{row.id}")

    def _profile(self, user_id: int) -> CourierProfileRow:
        profile = self.session.scalar(select(CourierProfileRow).where(CourierProfileRow.user_id == user_id))
        if profile is None:
            profile = CourierProfileRow(user_id=user_id)
            self.session.add(profile)
            self.session.flush()
        return profile
