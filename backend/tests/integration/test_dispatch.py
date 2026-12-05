import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.domain.enums import AssignmentAlgorithm, OrderStatus, Role
from app.domain.geo import GeoPoint
from app.domain.orders.states import OrderAction
from app.infrastructure.db import SessionLocal
from app.infrastructure.models import CourierProfileRow, NotificationRow, OrderRow, SettingsRow, UserRow
from app.services.dispatch import DispatchService
from app.services.workflow import OrderWorkflowService
from tests.factories import make_courier, make_order, make_user

# The restaurant from World stands at (49.8397, 24.0297).
NEAR = dict(lat=49.8400, lng=24.0300)
FAR = dict(lat=49.9000, lng=24.2000)


def courier_of(session, order_id):
    session.expire_all()
    return session.scalar(select(OrderRow.courier_id).where(OrderRow.id == order_id))


def to_ready(world, order_id):
    for action in ("accept", "prepare", "ready"):
        assert world.act(order_id, action).status_code == 200


def test_accept_assigns_nearest_free_courier(world, session):
    far, near = make_courier(session, **FAR), make_courier(session, **NEAR)
    order_id = world.place_delivery()
    assert courier_of(session, order_id) is None  # not before the restaurant accepts
    world.act(order_id, "accept")
    assert courier_of(session, order_id) == near.id
    texts = session.scalars(select(NotificationRow.text).where(NotificationRow.user_id == near.id)).all()
    assert texts == [f"Вам призначено замовлення №{order_id}"]
    assert far.id != near.id


def test_busy_and_off_shift_couriers_are_skipped(world, session):
    busy = make_courier(session, **NEAR)
    make_order(session, world.client_user, world.restaurant, status=OrderStatus.DELIVERING, courier_id=busy.id)
    make_courier(session, on_shift=False, **NEAR)
    free = make_courier(session, **FAR)
    order_id = world.place_delivery()
    world.act(order_id, "accept")
    assert courier_of(session, order_id) == free.id


def test_inactive_courier_is_skipped(world, session):
    make_courier(session, is_active=False, **NEAR)
    order_id = world.place_delivery()
    world.act(order_id, "accept")
    assert courier_of(session, order_id) is None


def test_least_loaded_strategy_from_settings(world, session):
    session.execute(SettingsRow.__table__.update().values(assignment_algorithm=AssignmentAlgorithm.LEAST_LOADED))
    session.execute(CourierProfileRow.__table__.delete())
    session.commit()
    near, far = make_courier(session, **NEAR), make_courier(session, **FAR)
    hour_ago = datetime.now(UTC) - timedelta(hours=1)
    session.execute(CourierProfileRow.__table__.update().values(shift_started_at=hour_ago))
    session.commit()
    for _ in range(2):  # near has already delivered twice this shift
        make_order(
            session,
            world.client_user,
            world.restaurant,
            status=OrderStatus.COMPLETED,
            courier_id=near.id,
            completed_at=datetime.now(UTC),
        )
    order_id = world.place_delivery()
    world.act(order_id, "accept")
    assert courier_of(session, order_id) == far.id


def test_pickup_order_gets_no_courier(world, session):
    make_courier(session, **NEAR)
    order_id = world.place()
    world.act(order_id, "accept")
    assert courier_of(session, order_id) is None


def test_waiting_orders_go_to_courier_starting_shift_oldest_first(world, session, login_as):
    courier = make_courier(session, on_shift=False)
    first, second = world.place_delivery(), world.place_delivery()
    world.act(second, "accept")
    world.act(first, "accept")
    assert courier_of(session, first) is None and courier_of(session, second) is None

    api = login_as(courier)
    response = api.put("/api/v1/courier/shift", json={"on_shift": True, **NEAR})
    assert response.status_code == 200, response.text
    assert response.json()["order"]["id"] == first
    assert courier_of(session, second) is None


def test_starting_shift_needs_position(session, login_as):
    api = login_as(make_courier(session, on_shift=False))
    response = api.put("/api/v1/courier/shift", json={"on_shift": True})
    assert response.status_code == 422 and response.json()["code"] == "point_required"


def test_full_delivery_frees_courier_for_next_order(world, session, login_as):
    courier = make_courier(session, **NEAR)
    api = login_as(courier)
    first, second = world.place_delivery(), world.place_delivery()
    world.act(first, "accept")
    world.act(second, "accept")
    assert courier_of(session, first) == courier.id and courier_of(session, second) is None

    # Not ready yet: the courier cannot take it.
    assert api.post(f"/api/v1/courier/orders/{first}/pick-up").status_code == 409
    world.act(first, "prepare")
    world.act(first, "ready")
    assert api.post(f"/api/v1/courier/orders/{first}/pick-up").json()["order"]["status"] == "delivering"

    state = api.post(f"/api/v1/courier/orders/{first}/deliver").json()
    assert state["order"]["id"] == second  # the next one right away
    assert (state["lat"], state["lng"]) == (49.85, 24.05)  # stands at the client's address
    assert world.client.get(f"/api/v1/orders/{first}").json()["status"] == "completed"
    assert world.payment_status(first).value == "paid"


def test_cancel_releases_courier_and_tells_them(world, session):
    courier = make_courier(session, **NEAR)
    first, second = world.place_delivery(), world.place_delivery()
    world.act(first, "accept")
    world.act(second, "accept")
    world.client.post(f"/api/v1/orders/{first}/cancel")

    assert courier_of(session, first) is None
    assert courier_of(session, second) == courier.id
    texts = session.scalars(select(NotificationRow.text).where(NotificationRow.user_id == courier.id)).all()
    assert f"Замовлення №{first} скасовано" in texts


def test_cannot_leave_shift_with_active_order(world, session, login_as):
    courier = make_courier(session, **NEAR)
    api = login_as(courier)
    world.act(world.place_delivery(), "accept")
    response = api.put("/api/v1/courier/shift", json={"on_shift": False})
    assert response.status_code == 409 and response.json()["code"] == "active_order"


def test_leave_shift_when_free(session, login_as):
    api = login_as(make_courier(session))
    assert api.put("/api/v1/courier/shift", json={"on_shift": False}).json()["on_shift"] is False


def test_other_courier_gets_404(world, session, login_as):
    make_courier(session, **NEAR)
    order_id = world.place_delivery()
    to_ready(world, order_id)
    stranger = login_as(make_courier(session, on_shift=False))
    assert stranger.post(f"/api/v1/courier/orders/{order_id}/pick-up").status_code == 404


def test_courier_routes_are_for_couriers_only(world):
    assert world.client.get("/api/v1/courier/current").status_code == 403


def test_admin_reassigns_before_pick_up(world, session):
    first = make_courier(session, **NEAR)
    second = make_courier(session, **FAR)
    waiting = world.place_delivery()
    order_id = world.place_delivery()
    world.act(order_id, "accept")
    assert courier_of(session, order_id) == first.id

    with SessionLocal() as db:
        DispatchService(db).reassign(order_id, second.id)
    assert courier_of(session, order_id) == second.id

    world.act(waiting, "accept")  # the released courier is free again
    assert courier_of(session, waiting) == first.id

    with SessionLocal() as db, pytest.raises(Exception) as busy:
        DispatchService(db).reassign(order_id, first.id)
    assert busy.value.code == "courier_unavailable"


# --- concurrency ----------------------------------------------------------------


def run_in_parallel(*jobs):
    barrier = threading.Barrier(len(jobs))

    def run(job):
        barrier.wait()
        try:
            job()
        except Exception as error:  # noqa: BLE001 - outcomes are checked through the database
            return error
        return None

    with ThreadPoolExecutor(len(jobs)) as pool:
        return list(pool.map(run, jobs))


def accept_in_own_session(manager_id, order_id):
    with SessionLocal() as db:
        OrderWorkflowService(db).perform(db.get(UserRow, manager_id), order_id, OrderAction.ACCEPT)


def start_shift_in_own_session(courier_id):
    with SessionLocal() as db:
        DispatchService(db).set_shift(db.get(UserRow, courier_id), True, GeoPoint(**NEAR))


def test_parallel_accepts_never_share_courier(world, session):
    courier = make_courier(session, **NEAR)
    orders = [world.place_delivery(), world.place_delivery()]
    manager_id = world.manager_user.id
    errors = run_in_parallel(*(lambda o=o: accept_in_own_session(manager_id, o) for o in orders))
    assert errors == [None, None]
    assigned = sorted((courier_of(session, o) for o in orders), key=lambda x: x is None)
    assert assigned == [courier.id, None]


def test_shift_start_racing_accept_never_loses_order(world, session):
    courier = make_courier(session, on_shift=False)
    order_id = world.place_delivery()
    manager_id = world.manager_user.id
    for _ in range(10):
        session.execute(
            OrderRow.__table__.update()
            .where(OrderRow.id == order_id)
            .values(status=OrderStatus.NEW, courier_id=None)
        )
        session.execute(
            CourierProfileRow.__table__.update()
            .where(CourierProfileRow.user_id == courier.id)
            .values(on_shift=False)
        )
        session.commit()
        errors = run_in_parallel(
            lambda: accept_in_own_session(manager_id, order_id),
            lambda: start_shift_in_own_session(courier.id),
        )
        assert errors == [None, None]
        assert courier_of(session, order_id) == courier.id


def test_unknown_courier_user_cannot_start_shift_as_client(session, login_as):
    api = login_as(make_user(session, role=Role.CLIENT))
    assert api.put("/api/v1/courier/shift", json={"on_shift": True, **NEAR}).status_code == 403
