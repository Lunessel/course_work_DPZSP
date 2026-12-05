"""Concrete order observers. They run inside the use case's transaction:
if the use case fails, their rows are rolled back and no message is sent."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import OrderStatus
from app.domain.orders.entities import OrderStatusChanged
from app.domain.orders.events import OrderEventPublisher, OrderObserver
from app.infrastructure.models import OrderStatusHistoryRow, RestaurantRow
from app.services.dispatch import DispatchService
from app.services.loyalty import LoyaltyService
from app.services.notify import push_order_update

S = OrderStatus

_CLIENT_TEXTS = {
    S.NEW: "Оплату отримано, замовлення №{id} передано закладу",
    S.ACCEPTED: "Замовлення №{id} прийнято закладом",
    S.PREPARING: "Замовлення №{id} вже готується",
    S.DELIVERING: "Кур’єр везе замовлення №{id}",
    S.COMPLETED: "Замовлення №{id} завершено. Смачного!",
    S.CANCELLED: "Замовлення №{id} скасовано",
}


def client_text(event: OrderStatusChanged) -> str | None:
    if event.previous is None:
        return None  # the client has just placed it and sees it on screen
    if event.current is S.READY:
        if event.order.is_delivery:
            return "Замовлення №{id} готове, чекаємо на кур’єра"
        return "Замовлення №{id} готове, можна забирати"
    return _CLIENT_TEXTS.get(event.current)


def manager_text(event: OrderStatusChanged) -> str | None:
    if event.current is S.NEW:
        return "Нове замовлення №{id}"
    if event.current is S.CANCELLED and event.previous not in (None, S.AWAITING_PAYMENT):
        return "Замовлення №{id} скасовано"
    return None


def courier_text(event: OrderStatusChanged) -> str | None:
    if event.current is S.READY:
        return "Замовлення №{id} готове, можна забирати в закладі"
    if event.current is S.CANCELLED:
        return "Замовлення №{id} скасовано"
    return None


class HistoryObserver(OrderObserver):
    def __init__(self, session: Session):
        self.session = session

    def on_status_changed(self, event: OrderStatusChanged) -> None:
        self.session.add(
            OrderStatusHistoryRow(
                order_id=event.order.id,
                previous=event.previous,
                status=event.current,
                created_at=event.occurred_at,
            )
        )


class NotificationObserver(OrderObserver):
    """Stores notifications and pushes the change to everyone involved.

    Everyone involved gets a live update so their screen can refresh; a stored
    notification is created only when the change matters to that person and
    they did not cause it themselves.
    """

    def __init__(self, session: Session, actor_id: int | None):
        self.session = session
        self.actor_id = actor_id

    def on_status_changed(self, event: OrderStatusChanged) -> None:
        order = event.order
        manager_id = self.session.scalar(
            select(RestaurantRow.manager_id).where(RestaurantRow.id == order.restaurant_id)
        )
        recipients = [(order.client_id, client_text(event))]
        # Managers do not see unpaid online orders at all.
        if manager_id is not None and event.current is not S.AWAITING_PAYMENT:
            recipients.append((manager_id, manager_text(event)))
        if order.courier_id is not None:
            recipients.append((order.courier_id, courier_text(event)))

        for user_id, template in recipients:
            text = None if template is None or user_id == self.actor_id else template.format(id=order.id)
            push_order_update(self.session, user_id, order.id, event.current, text)


class CourierAssignmentObserver(OrderObserver):
    """Sends a courier to accepted orders and frees couriers when an order ends.

    Attached last, so a courier hears about a cancellation before being released.
    The use case already holds `dispatch_lock`.
    """

    def __init__(self, dispatch: DispatchService):
        self.dispatch = dispatch

    def on_status_changed(self, event: OrderStatusChanged) -> None:
        order = event.order
        if event.current is S.ACCEPTED:
            self.dispatch.assign(order)
        elif event.current is S.COMPLETED and order.is_delivery:
            self.dispatch.finish_delivery(order)
        elif event.current is S.CANCELLED:
            self.dispatch.release(order)


class LoyaltyObserver(OrderObserver):
    """Awards bonus points for a completed order and returns points spent on a cancelled one."""

    def __init__(self, loyalty: LoyaltyService):
        self.loyalty = loyalty

    def on_status_changed(self, event: OrderStatusChanged) -> None:
        if event.current is S.COMPLETED:
            self.loyalty.earn(event.order)
        elif event.current is S.CANCELLED:
            self.loyalty.refund(event.order)


def build_publisher(session: Session, actor_id: int | None = None) -> OrderEventPublisher:
    publisher = OrderEventPublisher()
    publisher.attach(HistoryObserver(session))
    publisher.attach(NotificationObserver(session, actor_id))
    publisher.attach(LoyaltyObserver(LoyaltyService(session)))
    publisher.attach(CourierAssignmentObserver(DispatchService(session)))
    return publisher
