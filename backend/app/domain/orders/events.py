"""Reactions to order status changes (GoF Observer).

A use case changes an order, then hands the collected `OrderStatusChanged`
events to an `OrderEventPublisher`. The publisher does not know what happens
next: each attached `OrderObserver` reacts on its own (writes history, notifies
people, later awards bonuses or assigns a courier). A new reaction is a new
observer; the use cases stay unchanged.
"""

from abc import ABC, abstractmethod

from app.domain.orders.entities import OrderStatusChanged


class OrderObserver(ABC):
    @abstractmethod
    def on_status_changed(self, event: OrderStatusChanged) -> None: ...


class OrderEventPublisher:
    def __init__(self) -> None:
        self._observers: list[OrderObserver] = []

    def attach(self, observer: OrderObserver) -> None:
        self._observers.append(observer)

    def detach(self, observer: OrderObserver) -> None:
        self._observers.remove(observer)

    def publish(self, event: OrderStatusChanged) -> None:
        # A copy: an observer may detach itself while being notified.
        for observer in tuple(self._observers):
            observer.on_status_changed(event)

    def publish_all(self, events: list[OrderStatusChanged]) -> None:
        for event in events:
            self.publish(event)
