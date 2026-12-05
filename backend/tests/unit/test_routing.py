import httpx
import pytest

from app.domain.geo import GeoPoint as P
from app.domain.routing import Route, RouteUnavailable, StraightLineRouteProvider, position_at
from app.infrastructure.osrm import FallbackRouteProvider, OsrmRouteAdapter


def adapter(handler):
    return OsrmRouteAdapter("http://osrm/", httpx.Client(transport=httpx.MockTransport(handler)))


def ok(coordinates, duration=600):
    return httpx.Response(200, json={"code": "Ok", "routes": [{"duration": duration, "geometry": {"coordinates": coordinates}}]})


def test_adapter_swaps_lng_lat():
    def handler(request):
        assert request.url.path == "/route/v1/driving/24.0,49.8;24.1,49.9"
        assert request.url.params["geometries"] == "geojson"
        return ok([[24.0, 49.8], [24.05, 49.85], [24.1, 49.9]])

    route = adapter(handler).build(P(49.8, 24.0), P(49.9, 24.1))
    assert route == Route((P(49.8, 24.0), P(49.85, 24.05), P(49.9, 24.1)), 600.0, False)


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(500),
        httpx.Response(200, json={"code": "NoRoute"}),
        httpx.Response(200, text="oops"),
        httpx.Response(200, json={"code": "Ok", "routes": []}),
        ok([[24.0, 49.8]]),
    ],
)
def test_bad_answers_become_route_unavailable(response):
    with pytest.raises(RouteUnavailable):
        adapter(lambda request: response).build(P(49.8, 24.0), P(49.9, 24.1))


def test_network_error_becomes_route_unavailable():
    def handler(request):
        raise httpx.ConnectTimeout("slow", request=request)

    with pytest.raises(RouteUnavailable):
        adapter(handler).build(P(49.8, 24.0), P(49.9, 24.1))


def test_fallback_draws_straight_line():
    provider = FallbackRouteProvider(adapter(lambda r: httpx.Response(503)), StraightLineRouteProvider())
    route = provider.build(P(49.8, 24.0), P(49.9, 24.1))
    assert route.approximate is True
    assert route.points == (P(49.8, 24.0), P(49.9, 24.1))
    assert route.duration_s > 0


def test_fallback_keeps_good_route():
    provider = FallbackRouteProvider(adapter(lambda r: ok([[24.0, 49.8], [24.1, 49.9]])), StraightLineRouteProvider())
    assert provider.build(P(49.8, 24.0), P(49.9, 24.1)).approximate is False


def test_position_halfway_and_clamped():
    route = Route((P(0, 0), P(0, 2)), 100, False)
    point, progress = position_at(route, elapsed_s=5, speed=10)
    assert progress == pytest.approx(0.5)
    assert point.lng == pytest.approx(1, abs=0.01)
    assert position_at(route, 9999, 10) == (P(0, 2), 1.0)
    assert position_at(route, -5, 10)[1] == 0.0


def test_position_walks_along_segments():
    route = Route((P(0, 0), P(0, 1), P(1, 1)), 100, False)
    point, _ = position_at(route, elapsed_s=75, speed=1)
    assert point.lng == pytest.approx(1, abs=0.01)
    assert point.lat == pytest.approx(0.5, abs=0.02)


def test_same_point_route():
    assert position_at(Route((P(1, 1), P(1, 1)), 0, True), 5, 10) == (P(1, 1), 1.0)
