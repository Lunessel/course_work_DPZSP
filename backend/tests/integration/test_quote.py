from decimal import Decimal

import pytest

from app.domain.enums import OrderStatus, Role
from app.infrastructure.models import SettingsRow
from tests.factories import (
    give_premium,
    make_address,
    make_dish,
    make_order,
    make_restaurant,
    make_user,
    set_bonus_balance,
)

URL = "/api/v1/orders/quote"


@pytest.fixture
def world(session, login_as):
    """A restaurant with two dishes and a logged-in client whose address is 0 km away."""
    restaurant = make_restaurant(session, prep_minutes=20)
    pizza = make_dish(session, restaurant, name="Піца", price="100")
    soup = make_dish(session, restaurant, name="Суп", price="50")
    client_user = make_user(session)
    address = make_address(session, client_user, lat=restaurant.lat, lng=restaurant.lng)

    class World:
        pass

    w = World()
    w.restaurant, w.pizza, w.soup, w.user, w.address = restaurant, pizza, soup, client_user, address
    w.api = login_as(client_user)

    def body(**overrides):
        data = {
            "restaurant_id": restaurant.id,
            "items": [{"dish_id": pizza.id, "quantity": 2}, {"dish_id": soup.id, "quantity": 2}],
            "delivery_type": "standard",
            "address_id": address.id,
        }
        return data | overrides

    w.body = body
    return w


def update_settings(session, **values):
    settings = session.get(SettingsRow, 1)
    for key, value in values.items():
        setattr(settings, key, value)
    session.commit()


def amounts(data):
    return {line["kind"]: Decimal(line["amount"]) for line in data["lines"]}


def test_standard_quote(world):
    response = world.api.post(URL, json=world.body())
    assert response.status_code == 200, response.text
    data = response.json()
    assert amounts(data) == {"items": Decimal("300.00"), "delivery": Decimal("40.00")}
    assert data["total"] == "340.00" and data["food_total"] == "300.00"
    assert data["eta_minutes"] == 20
    assert [(i["name"], i["quantity"], i["line_total"]) for i in data["items"]] == [
        ("Піца", 2, "200.00"),
        ("Суп", 2, "100.00"),
    ]


def test_pickup_needs_no_address_and_is_free(world):
    data = world.api.post(URL, json=world.body(delivery_type="pickup", address_id=None)).json()
    assert data["total"] == "300.00" and "delivery" not in amounts(data)


def test_express_costs_more(world):
    data = world.api.post(URL, json=world.body(delivery_type="express")).json()
    assert amounts(data)["delivery"] == Decimal("60.00")


def test_client_supplied_prices_are_ignored(world):
    body = world.body()
    body["items"][0]["price"] = "1"
    body["total"] = "1"
    assert world.api.post(URL, json=body).json()["total"] == "340.00"


def test_same_dish_lines_are_merged(world):
    items = [{"dish_id": world.pizza.id, "quantity": 1}, {"dish_id": world.pizza.id, "quantity": 2}]
    data = world.api.post(URL, json=world.body(items=items)).json()
    assert [(i["dish_id"], i["quantity"]) for i in data["items"]] == [(world.pizza.id, 3)]


def test_merged_quantity_is_limited(world):
    items = [{"dish_id": world.pizza.id, "quantity": 30}, {"dish_id": world.pizza.id, "quantity": 30}]
    response = world.api.post(URL, json=world.body(items=items))
    assert response.status_code == 422


def test_discount_bonus_and_premium(session, world):
    update_settings(session, discount_tiers=[[1, 10]], bonus_max_share=Decimal("0.30"), premium_enabled=True)
    make_order(session, world.user, world.restaurant, status=OrderStatus.COMPLETED)
    set_bonus_balance(session, world.user, 500)
    give_premium(session, world.user)

    data = world.api.post(URL, json=world.body(delivery_type="express", bonus_points=500)).json()
    assert amounts(data) == {
        "items": Decimal("300.00"),
        "discount": Decimal("-30.00"),
        "bonus": Decimal("-81"),
        "delivery": Decimal("60.00"),
        "premium": Decimal("-40.00"),
    }
    assert data["bonus_spent"] == 81 and data["total"] == "209.00"


def test_expired_premium_or_disabled_program_gives_nothing(session, world):
    give_premium(session, world.user, days=-1)
    update_settings(session, premium_enabled=True)
    assert "premium" not in amounts(world.api.post(URL, json=world.body()).json())


def test_bonus_points_above_balance(session, world):
    set_bonus_balance(session, world.user, 10)
    response = world.api.post(URL, json=world.body(bonus_points=11))
    assert response.status_code == 422 and response.json()["code"] == "not_enough_bonus"


@pytest.mark.parametrize(
    "change,status,code",
    [
        ({"delivery_type": "standard", "address_id": None}, 422, "address_required"),
        ({"items": []}, 422, "validation_error"),
        ({"items": [{"dish_id": 1, "quantity": 0}]}, 422, "validation_error"),
        ({"delivery_type": "teleport"}, 422, "validation_error"),
        ({"restaurant_id": 999}, 404, "not_found"),
    ],
)
def test_invalid_requests(world, change, status, code):
    response = world.api.post(URL, json=world.body(**change))
    assert response.status_code == status, response.text
    assert response.json()["code"] == code


def test_dish_from_another_restaurant(session, world):
    other = make_dish(session, make_restaurant(session))
    items = [{"dish_id": other.id, "quantity": 1}]
    response = world.api.post(URL, json=world.body(items=items))
    assert response.status_code == 422 and response.json()["code"] == "unknown_dish"


def test_unavailable_dish(session, world):
    world.soup.is_available = False
    session.commit()
    response = world.api.post(URL, json=world.body())
    assert response.status_code == 409
    assert response.json()["code"] == "dishes_unavailable"
    assert response.json()["details"]["dishes"] == [{"id": world.soup.id, "name": "Суп"}]


def test_inactive_restaurant(session, world):
    world.restaurant.is_active = False
    session.commit()
    response = world.api.post(URL, json=world.body())
    assert response.status_code == 409 and response.json()["code"] == "restaurant_unavailable"


def test_foreign_address_is_not_found(session, world):
    stranger_address = make_address(session, make_user(session))
    response = world.api.post(URL, json=world.body(address_id=stranger_address.id))
    assert response.status_code == 404


def test_only_clients_can_quote(session, client, login_as, world):
    assert client.post(URL, json=world.body()).status_code == 401
    manager = login_as(make_user(session, role=Role.MANAGER))
    assert manager.post(URL, json=world.body()).status_code == 403
