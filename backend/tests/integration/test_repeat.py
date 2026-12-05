from decimal import Decimal

from sqlalchemy import func, select

from app.infrastructure.models import DishRow, OrderRow, RestaurantRow
from tests.factories import make_user, set_bonus_balance
from tests.integration.world import OK_CARD


def order_count(session) -> int:
    session.expire_all()
    return session.scalar(select(func.count()).select_from(OrderRow))


def set_price(session, dish, price):
    session.get(DishRow, dish.id).price = Decimal(price)
    session.commit()


def repeat(world, order_id, key=None):
    headers = {"Idempotency-Key": key} if key else {}
    return world.client.post(f"/api/v1/orders/{order_id}/repeat", headers=headers)


def test_repeat_uses_current_prices(world, session):
    original_id = world.place()  # 2 x 150
    set_price(session, world.dish, "170")
    response = repeat(world, original_id)
    assert response.status_code == 201, response.text
    copy = response.json()
    assert copy["id"] != original_id and copy["status"] == "new"
    assert copy["total"] == "340.00"
    assert copy["items"] == [{"dish_id": world.dish.id, "name": world.dish.name, "unit_price": "170.00", "quantity": 2}]
    assert world.client.get(f"/api/v1/orders/{original_id}").json()["total"] == "300.00"


def test_repeat_keeps_address_delivery_and_payment(world):
    original = world.client.get(f"/api/v1/orders/{world.place_delivery()}").json()
    copy = repeat(world, original["id"]).json()
    for key in ("delivery_type", "address_text", "restaurant"):
        assert copy[key] == original[key]
    assert copy["payment"] == {"method": "cash", "status": "pending"}


def test_online_repeat_waits_for_payment(world):
    original_id = world.place(payment_method="online")
    world.client.post(f"/api/v1/orders/{original_id}/pay", json={"card_number": OK_CARD})
    assert repeat(world, original_id).json()["status"] == "awaiting_payment"


def test_repeat_does_not_spend_points(world, session):
    set_bonus_balance(session, world.client_user, 100)
    body = {
        "restaurant_id": world.restaurant.id,
        "items": [{"dish_id": world.dish.id, "quantity": 2}],
        "delivery_type": "pickup",
        "payment_method": "cash",
        "bonus_points": 0,
    }
    original_id = world.client.post("/api/v1/orders", json=body).json()["id"]
    copy = repeat(world, original_id).json()
    assert copy["bonus_spent"] == 0
    assert all(line["kind"] != "bonus" for line in copy["lines"])


def test_unavailable_dish_blocks_repeat(world, session):
    original_id = world.place()
    before = order_count(session)
    session.get(DishRow, world.dish.id).is_available = False
    session.commit()
    response = repeat(world, original_id)
    assert response.status_code == 409 and response.json()["code"] == "dishes_unavailable"
    assert response.json()["details"]["dishes"] == [{"id": world.dish.id, "name": world.dish.name}]
    assert order_count(session) == before


def test_closed_restaurant_blocks_repeat(world, session):
    original_id = world.place()
    session.get(RestaurantRow, world.restaurant.id).is_active = False
    session.commit()
    response = repeat(world, original_id)
    assert response.status_code == 409 and response.json()["code"] == "restaurant_unavailable"


def test_repeat_of_cancelled_order_is_allowed(world):
    original_id = world.place()
    world.client.post(f"/api/v1/orders/{original_id}/cancel")
    assert repeat(world, original_id).status_code == 201


def test_foreign_order_cannot_be_repeated(world, session, login_as):
    original_id = world.place()
    stranger = login_as(make_user(session))
    assert stranger.post(f"/api/v1/orders/{original_id}/repeat").status_code == 404


def test_idempotency_key_returns_same_copy(world, session):
    original_id = world.place()
    first = repeat(world, original_id, key="repeat-1").json()
    second = repeat(world, original_id, key="repeat-1").json()
    assert first["id"] == second["id"]
    assert order_count(session) == 2


def test_repeat_notifies_manager_and_writes_history(world):
    copy = repeat(world, world.place()).json()
    assert [h["status"] for h in copy["history"]] == ["new"]
    assert len(world.manager.get("/api/v1/me/notifications").json()) == 2
