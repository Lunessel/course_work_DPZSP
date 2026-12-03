from app.domain.enums import DeliveryType, OrderStatus
from app.domain.orders.entities import OrderStatusChanged
from app.domain.orders.events import OrderEventPublisher, OrderObserver
from app.domain.orders.states import OrderAction
from app.services.observers import client_text, courier_text, manager_text
from tests.unit.helpers import order_with

S = OrderStatus


class Spy(OrderObserver):
    def __init__(self, log, name):
        self.log, self.name = log, name

    def on_status_changed(self, event):
        self.log.append((self.name, event))


def test_observers_called_in_order_and_detached():
    log, publisher = [], OrderEventPublisher()
    a, b = Spy(log, "a"), Spy(log, "b")
    publisher.attach(a)
    publisher.attach(b)
    publisher.publish("e1")
    publisher.detach(a)
    publisher.publish("e2")
    assert log == [("a", "e1"), ("b", "e1"), ("b", "e2")]


def test_observer_may_detach_itself_while_notified():
    log, publisher = [], OrderEventPublisher()

    class Once(OrderObserver):
        def on_status_changed(self, event):
            log.append(event)
            publisher.detach(self)

    publisher.attach(Once())
    publisher.publish_all(["e1", "e2"])
    assert log == ["e1"]


def test_order_actions_produce_events_for_publisher():
    order = order_with(S.NEW)
    order.perform(OrderAction.ACCEPT)
    order.perform(OrderAction.PREPARE)
    log, publisher = [], OrderEventPublisher()
    publisher.attach(Spy(log, "spy"))
    publisher.publish_all(order.pull_events())
    assert [(e.previous, e.current) for _, e in log] == [(S.NEW, S.ACCEPTED), (S.ACCEPTED, S.PREPARING)]


def event(previous, current, delivery=DeliveryType.STANDARD):
    return OrderStatusChanged(order_with(current, delivery), previous, current, None)


def test_client_is_not_told_about_own_new_order():
    assert client_text(event(None, S.NEW)) is None
    assert client_text(event(None, S.AWAITING_PAYMENT)) is None
    assert "прийнято" in client_text(event(S.NEW, S.ACCEPTED))


def test_ready_text_depends_on_delivery_type():
    assert "забирати" in client_text(event(S.PREPARING, S.READY, DeliveryType.PICKUP))
    assert "кур’єра" in client_text(event(S.PREPARING, S.READY))


def test_manager_hears_about_new_and_cancelled_paid_orders_only():
    assert manager_text(event(None, S.NEW)) is not None
    assert manager_text(event(S.AWAITING_PAYMENT, S.NEW)) is not None
    assert manager_text(event(S.ACCEPTED, S.CANCELLED)) is not None
    assert manager_text(event(S.AWAITING_PAYMENT, S.CANCELLED)) is None
    assert manager_text(event(S.NEW, S.ACCEPTED)) is None


def test_courier_hears_about_ready_and_cancelled():
    assert courier_text(event(S.PREPARING, S.READY)) is not None
    assert courier_text(event(S.ACCEPTED, S.CANCELLED)) is not None
    assert courier_text(event(S.READY, S.DELIVERING)) is None
