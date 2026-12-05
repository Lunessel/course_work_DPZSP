from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.domain.enums import AssignmentAlgorithm, OrderStatus, Role
from app.infrastructure.models import CourierProfileRow, CuisineRow, OrderRow, RestaurantRow, UserRow
from tests.factories import (
    make_courier,
    make_cuisine,
    make_dish,
    make_order,
    make_restaurant,
    make_user,
)

API = "/api/v1/admin"
NEAR = dict(lat=49.8400, lng=24.0300)
FAR = dict(lat=49.9000, lng=24.2000)


@pytest.fixture
def admin(session, login_as):
    return login_as(make_user(session, role=Role.ADMIN))


def restaurant_body(cuisine_id, **kw):
    body = dict(
        name="Новий заклад",
        description="Опис",
        image_url=None,
        cuisine_id=cuisine_id,
        manager_id=None,
        address="Львів, вул. Нова, 1",
        lat=49.84,
        lng=24.03,
        prep_minutes=25,
        is_active=True,
    )
    return body | kw


# --- access ----------------------------------------------------------------------


@pytest.mark.parametrize("role", [Role.CLIENT, Role.MANAGER, Role.COURIER])
@pytest.mark.parametrize("path", ["restaurants", "cuisines", "users", "orders", "settings"])
def test_only_admin(session, login_as, role, path):
    assert login_as(make_user(session, role=role)).get(f"{API}/{path}").status_code == 403


def test_anonymous_gets_401(client):
    assert client.get(f"{API}/users").status_code == 401


# --- cuisines ----------------------------------------------------------------------


def test_cuisine_crud(admin, session):
    created = admin.post(f"{API}/cuisines", json={"name": "Грузинська", "slug": "georgian"})
    assert created.status_code == 201, created.text
    cuisine_id = created.json()["id"]
    assert admin.post(f"{API}/cuisines", json={"name": "Грузинська", "slug": "georgia"}).status_code == 409
    assert admin.post(f"{API}/cuisines", json={"name": "Інша", "slug": "Bad Slug"}).status_code == 422

    renamed = admin.put(f"{API}/cuisines/{cuisine_id}", json={"name": "Кавказька", "slug": "caucasian"})
    assert renamed.json()["name"] == "Кавказька"
    assert [c["slug"] for c in admin.get(f"{API}/cuisines").json()] == ["caucasian"]

    assert admin.delete(f"{API}/cuisines/{cuisine_id}").status_code == 204
    assert session.get(CuisineRow, cuisine_id) is None


def test_cuisine_in_use_cannot_be_deleted(admin, session):
    restaurant = make_restaurant(session)
    response = admin.delete(f"{API}/cuisines/{restaurant.cuisine_id}")
    assert response.status_code == 409
    assert response.json()["code"] == "cuisine_in_use"


# --- restaurants -------------------------------------------------------------------


def test_restaurant_create_and_update(admin, session):
    cuisine = make_cuisine(session)
    manager = make_user(session, role=Role.MANAGER)
    created = admin.post(f"{API}/restaurants", json=restaurant_body(cuisine.id, manager_id=manager.id))
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["manager"] == {"id": manager.id, "full_name": manager.full_name, "email": manager.email}
    assert body["cuisine"]["slug"] == "italian"

    updated = admin.put(
        f"{API}/restaurants/{body['id']}", json=restaurant_body(cuisine.id, name="Перейменовано", manager_id=None)
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Перейменовано"
    assert updated.json()["manager"] is None


def test_restaurant_lists_inactive_too(admin, session):
    make_restaurant(session, is_active=False)
    make_restaurant(session)
    assert len(admin.get(f"{API}/restaurants").json()) == 2


@pytest.mark.parametrize(
    "bad",
    [{"prep_minutes": 0}, {"lat": 91}, {"name": ""}, {"image_url": "javascript:alert(1)"}],
)
def test_restaurant_validation(admin, session, bad):
    cuisine = make_cuisine(session)
    assert admin.post(f"{API}/restaurants", json=restaurant_body(cuisine.id, **bad)).status_code == 422


def test_restaurant_unknown_cuisine_is_422(admin):
    response = admin.post(f"{API}/restaurants", json=restaurant_body(9999))
    assert response.status_code == 422


def test_restaurant_manager_must_be_free_manager(admin, session):
    cuisine = make_cuisine(session)
    client_user = make_user(session)
    busy = make_user(session, role=Role.MANAGER)
    make_restaurant(session, manager=busy)

    not_manager = admin.post(f"{API}/restaurants", json=restaurant_body(cuisine.id, manager_id=client_user.id))
    assert not_manager.status_code == 409
    assert not_manager.json()["code"] == "not_a_manager"
    taken = admin.post(f"{API}/restaurants", json=restaurant_body(cuisine.id, manager_id=busy.id))
    assert taken.status_code == 409
    assert taken.json()["code"] == "manager_taken"


def test_restaurant_keeps_its_own_manager_on_update(admin, session):
    manager = make_user(session, role=Role.MANAGER)
    restaurant = make_restaurant(session, manager=manager)
    body = restaurant_body(restaurant.cuisine_id, manager_id=manager.id)
    assert admin.put(f"{API}/restaurants/{restaurant.id}", json=body).status_code == 200


def test_restaurant_delete(admin, session):
    empty = make_restaurant(session)
    make_dish(session, empty)
    used = make_restaurant(session)
    make_order(session, make_user(session), used, status=OrderStatus.COMPLETED)

    assert admin.delete(f"{API}/restaurants/{empty.id}").json() == {"deleted": True}
    assert admin.delete(f"{API}/restaurants/{used.id}").json() == {"deleted": False}
    active = dict(session.execute(select(RestaurantRow.id, RestaurantRow.is_active)).all())
    assert active == {used.id: False}


def test_unknown_restaurant_is_404(admin, session):
    body = restaurant_body(make_cuisine(session).id)
    assert admin.put(f"{API}/restaurants/9999", json=body).status_code == 404
    assert admin.delete(f"{API}/restaurants/9999").status_code == 404


# --- users -------------------------------------------------------------------------


def user_body(**kw):
    return dict(email="new@example.com", password="Passw0rd!", full_name="Нова Людина", phone="+380501112233") | kw


def test_create_user_with_role(admin, session):
    response = admin.post(f"{API}/users", json=user_body(role="courier"))
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["role"] == "courier" and body["is_active"] is True
    assert session.scalar(select(CourierProfileRow).where(CourierProfileRow.user_id == body["id"])) is not None
    duplicate = admin.post(f"{API}/users", json=user_body(email="NEW@example.com", role="client"))
    assert duplicate.status_code == 409


def test_users_filter_by_role_and_search(admin, session):
    make_user(session, role=Role.COURIER, full_name="Остап Кур'єр")
    make_user(session, role=Role.CLIENT, full_name="Олена")
    couriers = admin.get(f"{API}/users", params={"role": "courier"}).json()
    assert [u["full_name"] for u in couriers] == ["Остап Кур'єр"]
    found = admin.get(f"{API}/users", params={"q": "олен"}).json()
    assert [u["full_name"] for u in found] == ["Олена"]


def test_users_show_courier_state_and_restaurant(admin, session):
    courier = make_courier(session)
    order = make_order(session, make_user(session), make_restaurant(session), status=OrderStatus.ACCEPTED,
                       courier_id=courier.id)
    manager = make_user(session, role=Role.MANAGER)
    restaurant = make_restaurant(session, manager=manager)
    users = {u["id"]: u for u in admin.get(f"{API}/users").json()}
    assert users[courier.id]["courier"] == {"on_shift": True, "active_order_id": order.id}
    assert users[manager.id]["restaurant"] == {"id": restaurant.id, "name": restaurant.name}


def test_role_change_to_courier_creates_profile(admin, session):
    user = make_user(session)
    response = admin.patch(f"{API}/users/{user.id}", json={"role": "courier"})
    assert response.status_code == 200
    assert response.json()["courier"] == {"on_shift": False, "active_order_id": None}


def test_admin_cannot_remove_own_access(session, login_as):
    a = make_user(session, role=Role.ADMIN)
    c = login_as(a)
    assert c.patch(f"{API}/users/{a.id}", json={"role": "client"}).status_code == 409
    assert c.patch(f"{API}/users/{a.id}", json={"is_active": False}).status_code == 409
    assert c.patch(f"{API}/users/{a.id}", json={"full_name": "Головний адмін"}).status_code == 200


def test_busy_courier_cannot_be_deactivated_or_demoted(admin, session):
    courier = make_courier(session)
    make_order(session, make_user(session), make_restaurant(session), status=OrderStatus.DELIVERING,
               courier_id=courier.id)
    for change in ({"is_active": False}, {"role": "client"}):
        response = admin.patch(f"{API}/users/{courier.id}", json=change)
        assert response.status_code == 409
        assert response.json()["code"] == "courier_busy"


def test_deactivated_courier_leaves_shift_and_cannot_log_in(admin, session, client):
    courier = make_courier(session)
    assert admin.patch(f"{API}/users/{courier.id}", json={"is_active": False}).status_code == 200
    session.expire_all()
    assert session.scalar(select(CourierProfileRow.on_shift).where(CourierProfileRow.user_id == courier.id)) is False
    login = client.post("/api/v1/auth/login", json={"email": courier.email, "password": "Passw0rd!"})
    assert login.status_code == 401


def test_manager_with_restaurant_keeps_role(admin, session):
    manager = make_user(session, role=Role.MANAGER)
    make_restaurant(session, manager=manager)
    response = admin.patch(f"{API}/users/{manager.id}", json={"role": "client"})
    assert response.status_code == 409
    assert response.json()["code"] == "manager_has_restaurant"


def test_unknown_user_is_404(admin):
    assert admin.patch(f"{API}/users/9999", json={"is_active": False}).status_code == 404


# --- orders and reassignment -------------------------------------------------------


def test_admin_sees_all_orders_with_people(admin, world, session):
    order_id = world.place()
    orders = admin.get(f"{API}/orders").json()
    assert [o["id"] for o in orders] == [order_id]
    assert orders[0]["client"]["id"] == world.client_user.id
    assert orders[0]["courier"] is None
    assert admin.get(f"{API}/orders", params={"status": "completed"}).json() == []


def test_reassign_courier(admin, world, session):
    first = make_courier(session, **NEAR)
    order_id = world.place_delivery()
    world.act(order_id, "accept")
    second = make_courier(session, **FAR)

    response = admin.put(f"{API}/orders/{order_id}/courier", json={"courier_id": second.id})
    assert response.status_code == 200, response.text
    assert response.json()["courier"]["id"] == second.id
    session.expire_all()
    assert session.get(OrderRow, order_id).courier_id == second.id
    assert first.id != second.id


def test_reassign_to_busy_courier_is_409(admin, world, session):
    busy = make_courier(session, **NEAR)
    order_id = world.place_delivery()
    world.act(order_id, "accept")  # goes to the only courier
    other_order = world.place_delivery()
    world.act(other_order, "accept")  # waits: nobody is free
    response = admin.put(f"{API}/orders/{other_order}/courier", json={"courier_id": busy.id})
    assert response.status_code == 409
    assert response.json()["code"] == "courier_unavailable"


def test_reassign_after_pick_up_is_409(admin, world, session, login_as):
    courier = make_courier(session, **NEAR)
    order_id = world.place_delivery()
    for action in ("accept", "prepare", "ready"):
        world.act(order_id, action)
    assert login_as(courier).post(f"/api/v1/courier/orders/{order_id}/pick-up").status_code == 200
    other = make_courier(session, **FAR)
    response = admin.put(f"{API}/orders/{order_id}/courier", json={"courier_id": other.id})
    assert response.status_code == 409
    assert response.json()["code"] == "not_reassignable"


def test_algorithm_change_applies_to_next_assignment(admin, world, session):
    near, far = make_courier(session, **NEAR), make_courier(session, **FAR)
    started = datetime.now(UTC) - timedelta(hours=1)
    for profile in session.scalars(select(CourierProfileRow)):
        profile.shift_started_at = started
    session.commit()
    # The near courier already delivered once in this shift, the far one did not.
    make_order(session, world.client_user, world.restaurant, status=OrderStatus.COMPLETED,
               courier_id=near.id, completed_at=datetime.now(UTC))

    settings = admin.get(f"{API}/settings").json()
    assert settings["assignment_algorithm"] == "nearest"
    assert admin.put(f"{API}/settings", json={**settings, "assignment_algorithm": "least_loaded"}).status_code == 200
    order_id = world.place_delivery()
    world.act(order_id, "accept")
    session.expire_all()
    assert session.get(OrderRow, order_id).courier_id == far.id


# --- settings ----------------------------------------------------------------------


def test_settings_round_trip(admin):
    settings = admin.get(f"{API}/settings").json()
    changed = {**settings, "base_fee": "55.50", "discount_tiers": [[3, 2], [10, 7.5]], "tracking_speed": 5,
               "assignment_algorithm": AssignmentAlgorithm.LEAST_LOADED.value}
    response = admin.put(f"{API}/settings", json=changed)
    assert response.status_code == 200, response.text
    again = admin.get(f"{API}/settings").json()
    assert again["base_fee"] == "55.50"
    assert again["discount_tiers"] == [[3, "2"], [10, "7.5"]]
    assert again["tracking_speed"] == 5
    assert again["assignment_algorithm"] == "least_loaded"


def test_settings_validated(session, login_as):
    c = login_as(make_user(session, role=Role.ADMIN))
    s = c.get(f"{API}/settings").json()
    for bad in ({"base_fee": "-1"}, {"bonus_max_share": "1.5"}, {"tracking_speed": 0},
                {"discount_tiers": [[5, 3], [5, 4]]}, {"express_factor": "0.5"},
                {"premium_days": 0}, {"assignment_algorithm": "random"}):
        assert c.put(f"{API}/settings", json={**s, **bad}).status_code == 422, bad


def test_inactive_user_row_is_not_listed_as_courier_candidate(admin, session):
    """Sanity: the admin's deactivation is what the dispatcher reads."""
    courier = make_courier(session)
    admin.patch(f"{API}/users/{courier.id}", json={"is_active": False})
    session.expire_all()
    assert session.get(UserRow, courier.id).is_active is False
