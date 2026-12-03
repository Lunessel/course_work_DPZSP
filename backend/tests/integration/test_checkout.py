import threading
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.domain.enums import DeliveryType, PaymentMethod, Role
from app.infrastructure.db import SessionLocal
from app.infrastructure.models import (
    BonusTransactionRow,
    LoyaltyAccountRow,
    OrderRow,
    PaymentRow,
    SettingsRow,
)
from app.services.checkout import CartItem, CheckoutService, PlaceOrderRequest
from tests.factories import (
    make_address,
    make_dish,
    make_restaurant,
    make_user,
    set_bonus_balance,
)

ORDERS = "/api/v1/orders"


@pytest.fixture
def shop(session, login_as):
    restaurant = make_restaurant(session, prep_minutes=20)
    pizza = make_dish(session, restaurant, name="Піца", price="100")
    user = make_user(session)
    address = make_address(session, user, lat=restaurant.lat, lng=restaurant.lng, text="Львів, Зелена 1")

    class Shop:
        pass

    s = Shop()
    s.restaurant, s.pizza, s.user, s.address = restaurant, pizza, user, address
    s.api = login_as(user)
    s.body = lambda **o: {
        "restaurant_id": restaurant.id,
        "items": [{"dish_id": pizza.id, "quantity": 2}],
        "delivery_type": "standard",
        "address_id": address.id,
        "payment_method": "cash",
    } | o
    return s


def count(session, model):
    session.expire_all()
    return session.scalar(select(func.count()).select_from(model))


def test_place_cash_order(session, shop):
    response = shop.api.post(ORDERS, json=shop.body())
    assert response.status_code == 201, response.text
    order = response.json()
    assert order["status"] == "new"
    assert order["total"] == "240.00"
    assert order["address_text"] == "Львів, Зелена 1"
    assert order["restaurant"]["name"] == shop.restaurant.name
    assert order["payment"] == {"method": "cash", "status": "pending"}
    assert [(i["name"], i["quantity"], i["unit_price"]) for i in order["items"]] == [("Піца", 2, "100.00")]

    payment = session.scalar(select(PaymentRow))
    assert payment.amount == Decimal("240.00")


def test_online_order_awaits_payment(shop):
    order = shop.api.post(ORDERS, json=shop.body(payment_method="online")).json()
    assert order["status"] == "awaiting_payment"


def test_pickup_order_has_no_address(shop):
    order = shop.api.post(ORDERS, json=shop.body(delivery_type="pickup", address_id=None)).json()
    assert order["address_text"] is None and order["total"] == "200.00"


def test_same_idempotency_key_returns_same_order(session, shop):
    headers = {"Idempotency-Key": "attempt-1"}
    first = shop.api.post(ORDERS, json=shop.body(), headers=headers).json()
    second = shop.api.post(ORDERS, json=shop.body(), headers=headers).json()
    assert first["id"] == second["id"]
    assert count(session, OrderRow) == 1


def test_key_is_scoped_to_the_client(session, shop, login_as):
    shop.api.post(ORDERS, json=shop.body(), headers={"Idempotency-Key": "k"})
    other = make_user(session)
    other_address = make_address(session, other)
    response = login_as(other).post(
        ORDERS, json=shop.body(address_id=other_address.id), headers={"Idempotency-Key": "k"}
    )
    assert response.status_code == 201
    assert count(session, OrderRow) == 2


def test_too_long_key_is_rejected(shop):
    response = shop.api.post(ORDERS, json=shop.body(), headers={"Idempotency-Key": "x" * 65})
    assert response.status_code == 422


def test_parallel_requests_with_one_key_create_one_order(session, shop):
    barrier = threading.Barrier(2)
    results = []

    def place():
        with SessionLocal() as db:
            barrier.wait()
            order = CheckoutService(db).place(
                db.merge(shop.user),
                PlaceOrderRequest(
                    restaurant_id=shop.restaurant.id,
                    items=[CartItem(shop.pizza.id, 1)],
                    delivery_type=DeliveryType.PICKUP,
                    payment_method=PaymentMethod.CASH,
                ),
                idempotency_key="same",
            )
            results.append(order.id)

    threads = [threading.Thread(target=place) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(results) == 2 and results[0] == results[1]
    assert count(session, OrderRow) == 1


def test_order_keeps_price_after_menu_change(session, shop):
    order_id = shop.api.post(ORDERS, json=shop.body()).json()["id"]
    shop.pizza.price = Decimal("999")
    shop.pizza.name = "Нова піца"
    session.commit()
    order = shop.api.get(f"{ORDERS}/{order_id}").json()
    assert order["items"][0]["unit_price"] == "100.00" and order["items"][0]["name"] == "Піца"


def test_bonus_points_are_spent_once(session, shop):
    settings = session.get(SettingsRow, 1)
    settings.bonus_max_share = Decimal("0.30")
    session.commit()
    set_bonus_balance(session, shop.user, 50)

    order = shop.api.post(ORDERS, json=shop.body(bonus_points=50)).json()
    assert order["bonus_spent"] == 50
    session.expire_all()
    assert session.scalar(select(LoyaltyAccountRow.balance)) == 0
    assert session.scalar(select(BonusTransactionRow.amount)) == -50

    again = shop.api.post(ORDERS, json=shop.body(bonus_points=50))
    assert again.status_code == 422 and again.json()["code"] == "not_enough_bonus"


def test_list_and_get_only_own_orders(session, shop, login_as):
    order_id = shop.api.post(ORDERS, json=shop.body()).json()["id"]
    stranger = login_as(make_user(session))
    assert stranger.get(f"{ORDERS}/{order_id}").status_code == 404
    assert stranger.get(ORDERS).json() == []
    assert [o["id"] for o in shop.api.get(ORDERS).json()] == [order_id]


def test_validation_errors_create_nothing(session, shop):
    response = shop.api.post(ORDERS, json=shop.body(address_id=None))
    assert response.status_code == 422
    assert count(session, OrderRow) == 0 and count(session, PaymentRow) == 0


def test_only_clients_can_order(session, login_as, shop):
    courier = login_as(make_user(session, role=Role.COURIER))
    assert courier.post(ORDERS, json=shop.body()).status_code == 403


class TestAddresses:
    URL = "/api/v1/me/addresses"
    NEW = {"label": "Робота", "text": "Львів, Наукова 7", "lat": 49.81, "lng": 24.02}

    def test_create_list_delete(self, shop):
        created = shop.api.post(self.URL, json=self.NEW)
        assert created.status_code == 201
        labels = [a["label"] for a in shop.api.get(self.URL).json()]
        assert labels == ["Дім", "Робота"]
        assert shop.api.delete(f"{self.URL}/{created.json()['id']}").status_code == 204
        assert len(shop.api.get(self.URL).json()) == 1

    def test_cannot_delete_foreign_address(self, session, shop, login_as):
        stranger = login_as(make_user(session))
        assert stranger.delete(f"{self.URL}/{shop.address.id}").status_code == 404

    @pytest.mark.parametrize("change", [{"lat": 91}, {"lng": -181}, {"text": ""}, {"label": "x" * 51}])
    def test_validation(self, shop, change):
        assert shop.api.post(self.URL, json=self.NEW | change).status_code == 422
