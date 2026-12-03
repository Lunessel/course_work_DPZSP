"""Order lifecycle (GoF State).

Each status has its own `OrderState` object that answers one question: which
actions are allowed here and where do they lead. By default every action is
refused; a state overrides only the transitions it permits. `Order.perform()`
asks the current state for the next status, so the transition table lives in
these classes instead of `if status == ...` chains across the services.

Who may perform an action (client, manager, courier) is not the state's
concern: the workflow service checks that.
"""

from __future__ import annotations

from abc import ABC
from enum import StrEnum
from typing import TYPE_CHECKING

from app.domain.enums import OrderStatus
from app.domain.errors import InvalidTransition

if TYPE_CHECKING:
    from app.domain.orders.entities import Order


class OrderAction(StrEnum):
    CONFIRM_PAYMENT = "confirm_payment"
    ACCEPT = "accept"
    REJECT = "reject"
    PREPARE = "prepare"
    MARK_READY = "mark_ready"
    PICK_UP = "pick_up"
    DELIVER = "deliver"
    HAND_OVER = "hand_over"
    CANCEL = "cancel"


class OrderState(ABC):
    status: OrderStatus

    def _deny(self, action: OrderAction) -> OrderStatus:
        raise InvalidTransition(
            "Ця дія недоступна для замовлення в поточному стані",
            {"status": self.status.value, "action": action.value},
        )

    def confirm_payment(self, order: Order) -> OrderStatus:
        return self._deny(OrderAction.CONFIRM_PAYMENT)

    def accept(self, order: Order) -> OrderStatus:
        return self._deny(OrderAction.ACCEPT)

    def reject(self, order: Order) -> OrderStatus:
        return self._deny(OrderAction.REJECT)

    def prepare(self, order: Order) -> OrderStatus:
        return self._deny(OrderAction.PREPARE)

    def mark_ready(self, order: Order) -> OrderStatus:
        return self._deny(OrderAction.MARK_READY)

    def pick_up(self, order: Order) -> OrderStatus:
        return self._deny(OrderAction.PICK_UP)

    def deliver(self, order: Order) -> OrderStatus:
        return self._deny(OrderAction.DELIVER)

    def hand_over(self, order: Order) -> OrderStatus:
        return self._deny(OrderAction.HAND_OVER)

    def cancel(self, order: Order) -> OrderStatus:
        return self._deny(OrderAction.CANCEL)


class AwaitingPaymentState(OrderState):
    status = OrderStatus.AWAITING_PAYMENT

    def confirm_payment(self, order: Order) -> OrderStatus:
        return OrderStatus.NEW

    def cancel(self, order: Order) -> OrderStatus:
        return OrderStatus.CANCELLED


class NewState(OrderState):
    status = OrderStatus.NEW

    def accept(self, order: Order) -> OrderStatus:
        return OrderStatus.ACCEPTED

    def reject(self, order: Order) -> OrderStatus:
        return OrderStatus.CANCELLED

    def cancel(self, order: Order) -> OrderStatus:
        return OrderStatus.CANCELLED


class AcceptedState(OrderState):
    status = OrderStatus.ACCEPTED

    def prepare(self, order: Order) -> OrderStatus:
        return OrderStatus.PREPARING

    def cancel(self, order: Order) -> OrderStatus:
        return OrderStatus.CANCELLED


class PreparingState(OrderState):
    status = OrderStatus.PREPARING

    def mark_ready(self, order: Order) -> OrderStatus:
        return OrderStatus.READY


class ReadyState(OrderState):
    status = OrderStatus.READY

    def pick_up(self, order: Order) -> OrderStatus:
        if not order.is_delivery or order.courier_id is None:
            return self._deny(OrderAction.PICK_UP)
        return OrderStatus.DELIVERING

    def hand_over(self, order: Order) -> OrderStatus:
        if order.is_delivery:
            return self._deny(OrderAction.HAND_OVER)
        return OrderStatus.COMPLETED


class DeliveringState(OrderState):
    status = OrderStatus.DELIVERING

    def deliver(self, order: Order) -> OrderStatus:
        return OrderStatus.COMPLETED


class CompletedState(OrderState):
    status = OrderStatus.COMPLETED


class CancelledState(OrderState):
    status = OrderStatus.CANCELLED


_STATES: dict[OrderStatus, OrderState] = {
    state.status: state
    for state in (
        AwaitingPaymentState(),
        NewState(),
        AcceptedState(),
        PreparingState(),
        ReadyState(),
        DeliveringState(),
        CompletedState(),
        CancelledState(),
    )
}


def state_for(status: OrderStatus) -> OrderState:
    return _STATES[status]
