import threading

import pytest
from sqlalchemy import select

from app.domain.enums import OrderStatus, PaymentStatus, Role
from app.domain.orders.states import OrderAction
from app.infrastructure.db import SessionLocal
from app.infrastructure.models import DishRow, PaymentRow
from app.services.workflow import OrderWorkflowService
from tests.factories import make_address, make_dish, make_restaurant, make_user

OK_CARD = "4242 4242 4242 4242"


class World:
    """A restaurant with its manager and a client who can place orders there."""

    def __init__(self, session, login_as):
        self.session = session
        self.manager_user = make_user(session, role=Role.MANAGER)
        self.restaurant = make_restaurant(session, manager=self.manager_user)
        self.dish = make_dish(session, self.restaurant, price="150")
        self.client_user = make_user(session)
        self.client = login_as(self.client_user)
        self.manager = login_as(self.manager_user)

    def place(self, payment_method="cash", delivery_type="pickup") -> int:
        body = {
            "restaurant_id": self.restaurant.id,
            "items": [{"dish_id": self.dish.id, "quantity": 2}],
            "delivery_type": delivery_type,
            "payment_method": payment_method,
        }
        response = self.client.post("/api/v1/orders", json=body)
        assert response.status_code == 201, response.text
        return response.json()["id"]

    def act(self, order_id: int, action: str):
        return self.manager.post(f"/api/v1/manager/orders/{order_id}/{action}")

    def payment_status(self, order_id: int) -> PaymentStatus:
        self.session.expire_all()
        return self.session.scalar(select(PaymentRow.status).where(PaymentRow.order_id == order_id))


@pytest.fixture
def world(session, login_as):
    return World(session, login_as)


def test_manager_completes_pickup_order_and_cash_is_settled(world):
    order_id = world.place()
    for action, status in [
        ("accept", "accepted"),
        ("prepare", "preparing"),
        ("ready", "ready"),
        ("hand-over", "completed"),
    ]:
        response = world.act(order_id, action)
        assert response.status_code == 200, response.text
        assert response.json()["status"] == status
    assert response.json()["payment"]["status"] == "paid"
    assert world.payment_status(order_id) == PaymentStatus.PAID


def test_queue_shows_client_contacts_oldest_first(world):
    first, second = world.place(), world.place()
    queue = world.manager.get("/api/v1/manager/orders").json()
    assert [o["id"] for o in queue] == [first, second]
    assert queue[0]["client_name"] == world.client_user.full_name


def test_finished_orders_leave_the_queue(world):
    order_id = world.place()
    world.act(order_id, "reject")
    assert world.manager.get("/api/v1/manager/orders").json() == []


def test_delivery_order_cannot_be_handed_over_by_manager(world, session):
    address = make_address(session, world.client_user)
    body = {
        "restaurant_id": world.restaurant.id,
        "items": [{"dish_id": world.dish.id, "quantity": 1}],
        "delivery_type": "standard",
        "address_id": address.id,
        "payment_method": "cash",
    }
    order_id = world.client.post("/api/v1/orders", json=body).json()["id"]
    for action in ("accept", "prepare", "ready"):
        world.act(order_id, action)
    response = world.act(order_id, "hand-over")
    assert response.status_code == 409
    assert response.json()["code"] == "invalid_transition"


def test_unpaid_online_order_is_invisible_to_manager(world):
    order_id = world.place(payment_method="online")
    assert world.manager.get("/api/v1/manager/orders").json() == []
    assert world.act(order_id, "accept").status_code == 404

    world.client.post(f"/api/v1/orders/{order_id}/pay", json={"card_number": OK_CARD})
    assert [o["id"] for o in world.manager.get("/api/v1/manager/orders").json()] == [order_id]


def test_other_restaurants_manager_gets_404(world, session, login_as):
    order_id = world.place()
    stranger = make_user(session, role=Role.MANAGER)
    make_restaurant(session, manager=stranger)
    response = login_as(stranger).post(f"/api/v1/manager/orders/{order_id}/accept")
    assert response.status_code == 404


def test_manager_without_restaurant(session, login_as):
    api = login_as(make_user(session, role=Role.MANAGER))
    response = api.get("/api/v1/manager/orders")
    assert response.status_code == 404 and response.json()["code"] == "no_restaurant"


def test_client_cannot_use_manager_routes(world):
    order_id = world.place()
    assert world.client.get("/api/v1/manager/orders").status_code == 403
    assert world.client.post(f"/api/v1/manager/orders/{order_id}/accept").status_code == 403


def test_manager_cannot_cancel_as_client(world):
    order_id = world.place()
    assert world.manager.post(f"/api/v1/orders/{order_id}/cancel").status_code == 403


def test_client_cancels_paid_order_and_gets_refund(world):
    order_id = world.place(payment_method="online")
    world.client.post(f"/api/v1/orders/{order_id}/pay", json={"card_number": OK_CARD})
    world.act(order_id, "accept")

    response = world.client.post(f"/api/v1/orders/{order_id}/cancel")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "cancelled"
    assert response.json()["payment"]["status"] == "refunded"


def test_cancel_unpaid_order(world):
    order_id = world.place(payment_method="online")
    response = world.client.post(f"/api/v1/orders/{order_id}/cancel")
    assert response.json()["status"] == "cancelled"
    assert world.payment_status(order_id) == PaymentStatus.CANCELLED


def test_cancel_after_cooking_started_is_conflict(world):
    order_id = world.place()
    world.act(order_id, "accept")
    world.act(order_id, "prepare")
    response = world.client.post(f"/api/v1/orders/{order_id}/cancel")
    assert response.status_code == 409
    assert response.json()["details"] == {"status": "preparing", "action": "cancel"}
    assert world.payment_status(order_id) == PaymentStatus.PENDING


def test_client_cannot_cancel_foreign_order(world, session, login_as):
    order_id = world.place()
    stranger = login_as(make_user(session))
    assert stranger.post(f"/api/v1/orders/{order_id}/cancel").status_code == 404


def test_parallel_accepts_change_status_once(world, session):
    order_id = world.place()
    barrier = threading.Barrier(2)
    outcomes = []

    def accept():
        with SessionLocal() as db:
            manager = db.merge(world.manager_user)
            barrier.wait()
            try:
                OrderWorkflowService(db).perform(manager, order_id, OrderAction.ACCEPT)
                outcomes.append("ok")
            except Exception as error:  # noqa: BLE001 - the loser must get a conflict
                outcomes.append(getattr(error, "code", repr(error)))

    threads = [threading.Thread(target=accept) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(outcomes) == ["invalid_transition", "ok"]


# --- menu -------------------------------------------------------------------

DISH = {"name": "Борщ", "description": "З пампушками", "price": "95.50", "category": "Супи"}


def test_manager_creates_updates_and_deletes_dish(world):
    created = world.manager.post("/api/v1/manager/dishes", json=DISH)
    assert created.status_code == 201, created.text
    dish_id = created.json()["id"]
    assert created.json()["price"] == "95.50"

    updated = world.manager.put(f"/api/v1/manager/dishes/{dish_id}", json=DISH | {"price": "99"})
    assert updated.json()["price"] == "99.00"

    names = [d["name"] for d in world.manager.get("/api/v1/manager/dishes").json()]
    assert "Борщ" in names

    deleted = world.manager.delete(f"/api/v1/manager/dishes/{dish_id}")
    assert deleted.json() == {"deleted": True}
    assert dish_id not in [d["id"] for d in world.manager.get("/api/v1/manager/dishes").json()]


def test_ordered_dish_is_hidden_not_deleted(world):
    world.place()
    response = world.manager.delete(f"/api/v1/manager/dishes/{world.dish.id}")
    assert response.json() == {"deleted": False}
    world.session.expire_all()
    assert world.session.get(DishRow, world.dish.id).is_available is False


def test_manager_cannot_touch_other_restaurants_dish(world, session):
    foreign = make_dish(session, make_restaurant(session))
    assert world.manager.put(f"/api/v1/manager/dishes/{foreign.id}", json=DISH).status_code == 404
    assert world.manager.delete(f"/api/v1/manager/dishes/{foreign.id}").status_code == 404


@pytest.mark.parametrize(
    "patch",
    [{"price": "0"}, {"price": "1.001"}, {"name": "  "}, {"image_url": "javascript:alert(1)"}],
)
def test_invalid_dish_is_rejected(world, patch):
    assert world.manager.post("/api/v1/manager/dishes", json=DISH | patch).status_code == 422
