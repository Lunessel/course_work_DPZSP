import itertools

import pytest

from app.domain.enums import DeliveryType as T
from app.domain.enums import OrderStatus as S
from app.domain.errors import InvalidTransition
from app.domain.orders.states import OrderAction as A
from tests.unit.helpers import order_with

ALLOWED = {
    (S.AWAITING_PAYMENT, A.CONFIRM_PAYMENT): S.NEW,
    (S.AWAITING_PAYMENT, A.CANCEL): S.CANCELLED,
    (S.NEW, A.ACCEPT): S.ACCEPTED,
    (S.NEW, A.REJECT): S.CANCELLED,
    (S.NEW, A.CANCEL): S.CANCELLED,
    (S.ACCEPTED, A.PREPARE): S.PREPARING,
    (S.ACCEPTED, A.CANCEL): S.CANCELLED,
    (S.PREPARING, A.MARK_READY): S.READY,
    (S.READY, A.PICK_UP): S.DELIVERING,
    (S.DELIVERING, A.DELIVER): S.COMPLETED,
}


@pytest.mark.parametrize("status,action", list(itertools.product(S, A)))
def test_delivery_matrix(status, action):
    order = order_with(status, T.STANDARD, courier_id=7)
    if (status, action) in ALLOWED:
        order.perform(action)
        assert order.status is ALLOWED[status, action]
        assert len(order.pull_events()) == 1
    else:
        with pytest.raises(InvalidTransition):
            order.perform(action)
        assert order.status is status
        assert order.pull_events() == []


def test_pickup_order_is_handed_over():
    order = order_with(S.READY, T.PICKUP)
    order.perform(A.HAND_OVER)
    assert order.status is S.COMPLETED
    assert order.completed_at is not None


def test_pickup_order_has_no_courier_leg():
    with pytest.raises(InvalidTransition):
        order_with(S.READY, T.PICKUP, courier_id=7).perform(A.PICK_UP)


def test_pick_up_requires_courier():
    with pytest.raises(InvalidTransition):
        order_with(S.READY, T.STANDARD).perform(A.PICK_UP)


def test_pick_up_starts_delivery_clock():
    order = order_with(S.READY, T.EXPRESS, courier_id=3)
    order.perform(A.PICK_UP)
    assert order.delivering_started_at is not None


def test_refusal_names_status_and_action():
    with pytest.raises(InvalidTransition) as error:
        order_with(S.PREPARING).perform(A.CANCEL)
    assert error.value.details == {"status": "preparing", "action": "cancel"}
    assert error.value.status == 409
