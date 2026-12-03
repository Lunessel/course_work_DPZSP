import threading

import pytest
from sqlalchemy import select, text

from app.domain import payments
from app.domain.enums import OrderStatus, PaymentStatus
from app.infrastructure.db import SessionLocal
from app.infrastructure.models import OrderRow, PaymentRow
from app.services.payments import PaymentService
from tests.factories import make_dish, make_restaurant, make_user

OK = "4242 4242 4242 4242"
DECLINED = "4000 0000 0000 0002"


@pytest.fixture
def online_order(session, login_as):
    restaurant = make_restaurant(session)
    dish = make_dish(session, restaurant, price="100")
    user = make_user(session)
    api = login_as(user)
    body = {
        "restaurant_id": restaurant.id,
        "items": [{"dish_id": dish.id, "quantity": 1}],
        "delivery_type": "pickup",
        "payment_method": "online",
    }
    order = api.post("/api/v1/orders", json=body).json()
    assert order["status"] == "awaiting_payment"

    class Ctx:
        pass

    ctx = Ctx()
    ctx.api, ctx.user, ctx.id = api, user, order["id"]
    ctx.pay = lambda card=OK: api.post(f"/api/v1/orders/{order['id']}/pay", json={"card_number": card})
    return ctx


def payment_row(session):
    session.expire_all()
    return session.scalar(select(PaymentRow))


def test_successful_payment(session, online_order):
    response = online_order.pay()
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "new"
    assert response.json()["payment"]["status"] == "paid"
    assert payment_row(session).reference.startswith("SIM-")


def test_declined_then_retry(session, online_order):
    declined = online_order.pay(DECLINED)
    assert declined.status_code == 409 and declined.json()["code"] == "payment_declined"
    assert payment_row(session).status == PaymentStatus.FAILED
    assert online_order.api.get(f"/api/v1/orders/{online_order.id}").json()["status"] == "awaiting_payment"

    assert online_order.pay().status_code == 200
    assert payment_row(session).status == PaymentStatus.PAID


def test_second_payment_is_rejected(online_order):
    online_order.pay()
    response = online_order.pay()
    assert response.status_code == 409 and response.json()["code"] == "not_payable"


def test_invalid_card(online_order):
    response = online_order.pay("1234")
    assert response.status_code == 422 and response.json()["code"] == "invalid_card"


def test_cash_order_cannot_be_paid_online(session, online_order):
    restaurant = make_restaurant(session)
    dish = make_dish(session, restaurant)
    body = {
        "restaurant_id": restaurant.id,
        "items": [{"dish_id": dish.id, "quantity": 1}],
        "delivery_type": "pickup",
        "payment_method": "cash",
    }
    cash_id = online_order.api.post("/api/v1/orders", json=body).json()["id"]
    response = online_order.api.post(f"/api/v1/orders/{cash_id}/pay", json={"card_number": OK})
    assert response.status_code == 409


def test_foreign_order_is_not_found(session, login_as, online_order):
    stranger = login_as(make_user(session))
    response = stranger.post(f"/api/v1/orders/{online_order.id}/pay", json={"card_number": OK})
    assert response.status_code == 404


def test_card_number_is_never_stored_or_echoed(session, online_order):
    response = online_order.pay()
    assert "4242" not in response.text
    declined = online_order.pay("4242 4242 4242 424x")
    assert "424x" not in declined.text
    dump = session.execute(text("SELECT row_to_json(p)::text FROM payments p")).scalars().all()
    dump += session.execute(text("SELECT row_to_json(o)::text FROM orders o")).scalars().all()
    assert not any("4242" in row for row in dump)


def test_parallel_payments_charge_once(session, online_order, monkeypatch):
    charges = []
    original = payments.OnlinePaymentProcessor.charge

    def counting_charge(self, amount, card):
        charges.append(amount)
        return original(self, amount, card)

    monkeypatch.setattr(payments.OnlinePaymentProcessor, "charge", counting_charge)
    barrier = threading.Barrier(2)
    outcomes = []

    def pay():
        with SessionLocal() as db:
            user = db.merge(online_order.user)
            barrier.wait()
            try:
                PaymentService(db).pay(user, online_order.id, OK)
                outcomes.append("paid")
            except Exception as error:  # noqa: BLE001 - the loser must get a conflict
                outcomes.append(getattr(error, "code", repr(error)))

    threads = [threading.Thread(target=pay) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(outcomes) == ["not_payable", "paid"]
    assert len(charges) == 1
    session.expire_all()
    assert session.scalar(select(OrderRow.status)) == OrderStatus.NEW
