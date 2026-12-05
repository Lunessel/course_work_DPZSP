from datetime import timedelta

import pytest

from app.domain.enums import Role
from app.domain.errors import DomainError
from app.domain.geo import GeoPoint
from app.domain.orders.states import OrderAction
from app.domain.routing import Route, RouteProvider
from app.infrastructure.db import SessionLocal
from app.infrastructure.models import OrderRow, UserRow
from app.services.tracking import TrackingService
from app.services.workflow import OrderWorkflowService
from tests.factories import make_courier, make_user

NEAR = dict(lat=49.8400, lng=24.0300)


class RecordingProvider(RouteProvider):
    """Stands in for OSRM: a road route with a bend, and a log of requests."""

    def __init__(self):
        self.calls = []

    def build(self, start, end):
        self.calls.append((start, end))
        bend = GeoPoint(start.lat, end.lng)
        return Route((start, bend, end), 600.0, False)


@pytest.fixture
def provider(monkeypatch):
    recording = RecordingProvider()
    monkeypatch.setattr("app.services.workflow.default_route_provider", lambda: recording)
    return recording


@pytest.fixture
def delivery(world, session, login_as):
    courier = make_courier(session, **NEAR)
    order_id = world.place_delivery()
    for action in ("accept", "prepare", "ready"):
        assert world.act(order_id, action).status_code == 200

    class Ctx:
        pass

    ctx = Ctx()
    ctx.id, ctx.courier, ctx.courier_api = order_id, courier, login_as(courier)
    ctx.pick_up = lambda: ctx.courier_api.post(f"/api/v1/courier/orders/{order_id}/pick-up")
    return ctx


def test_no_route_before_pick_up(world, delivery):
    t = world.client.get(f"/api/v1/orders/{delivery.id}/tracking").json()
    assert t["status"] == "ready"
    assert t["route"] is None and t["position"] is None and t["eta_seconds"] is None
    assert t["restaurant"] == {"lat": 49.8397, "lng": 24.0297}
    assert t["destination"] == {"lat": 49.85, "lng": 24.05}


def test_pick_up_stores_road_route(world, delivery, provider):
    assert delivery.pick_up().status_code == 200
    assert provider.calls == [(GeoPoint(49.8397, 24.0297), GeoPoint(49.85, 24.05))]

    t = world.client.get(f"/api/v1/orders/{delivery.id}/tracking").json()
    assert t["status"] == "delivering"
    assert len(t["route"]) == 3 and t["approximate"] is False
    assert 0 <= t["progress"] < 0.1
    assert 0 < t["eta_seconds"] <= 600 / 20


def test_straight_line_when_routing_is_down(world, delivery):
    delivery.pick_up()  # the autouse fixture gives the straight-line provider
    t = world.client.get(f"/api/v1/orders/{delivery.id}/tracking").json()
    assert t["approximate"] is True and len(t["route"]) == 2


def test_position_moves_with_time(world, session, delivery, provider):
    delivery.pick_up()
    client = session.get(UserRow, world.client_user.id)
    service = TrackingService(session)
    started = service.track(client, delivery.id)
    begun = session.get(OrderRow, delivery.id).delivering_started_at
    halfway = service.track(client, delivery.id, now=begun + timedelta(seconds=15))  # 600 s / speed 20 / 2
    arrived = service.track(client, delivery.id, now=begun + timedelta(hours=1))
    assert started.progress < halfway.progress < arrived.progress == 1.0
    assert halfway.progress == pytest.approx(0.5)
    assert halfway.eta_seconds == 15
    assert arrived.position == GeoPoint(49.85, 24.05) and arrived.eta_seconds == 0


def test_completed_order_shows_destination(world, delivery):
    delivery.pick_up()
    delivery.courier_api.post(f"/api/v1/courier/orders/{delivery.id}/deliver")
    t = world.client.get(f"/api/v1/orders/{delivery.id}/tracking").json()
    assert t["status"] == "completed" and t["progress"] == 1.0
    assert t["position"] == t["destination"]


def test_who_may_track(world, session, login_as, delivery):
    delivery.pick_up()
    url = f"/api/v1/orders/{delivery.id}/tracking"
    assert delivery.courier_api.get(url).status_code == 200
    assert login_as(make_user(session, role=Role.ADMIN)).get(url).status_code == 200
    assert login_as(make_user(session)).get(url).status_code == 404
    assert world.manager.get(url).status_code == 404
    assert login_as(make_courier(session, on_shift=False)).get(url).status_code == 404


def test_route_is_not_requested_for_someone_elses_order(session, login_as, delivery, provider):
    stranger = login_as(make_courier(session, on_shift=False))
    assert stranger.post(f"/api/v1/courier/orders/{delivery.id}/pick-up").status_code == 404
    assert provider.calls == []


def test_failed_pick_up_keeps_stored_route(world, session, delivery, provider):
    delivery.pick_up()
    first = world.client.get(f"/api/v1/orders/{delivery.id}/tracking").json()["route"]

    provider.build = lambda start, end: Route((start, end), 1.0, True)  # a different route
    with SessionLocal() as db, pytest.raises(DomainError) as again:
        courier = db.get(UserRow, delivery.courier.id)
        OrderWorkflowService(db, provider).perform(courier, delivery.id, OrderAction.PICK_UP)
    assert again.value.code == "invalid_transition"
    assert world.client.get(f"/api/v1/orders/{delivery.id}/tracking").json()["route"] == first
