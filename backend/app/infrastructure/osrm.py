"""OSRM routing behind the app's `RouteProvider` interface (GoF Adapter).

OSRM wants "lng,lat" pairs in the URL path and answers with GeoJSON
coordinates, also as [lng, lat]. The adapter hides that format and any
network trouble: the rest of the app only sees `Route` or `RouteUnavailable`.
"""

import httpx

from app.config import get_settings
from app.domain.geo import GeoPoint
from app.domain.routing import Route, RouteProvider, RouteUnavailable, StraightLineRouteProvider

TIMEOUT_S = 3


class OsrmRouteAdapter(RouteProvider):
    def __init__(self, base_url: str, client: httpx.Client):
        self._url = base_url.rstrip("/")
        self._client = client

    def build(self, start: GeoPoint, end: GeoPoint) -> Route:
        url = f"{self._url}/route/v1/driving/{start.lng},{start.lat};{end.lng},{end.lat}"
        try:
            response = self._client.get(
                url, params={"overview": "full", "geometries": "geojson"}, timeout=TIMEOUT_S
            )
            response.raise_for_status()
            data = response.json()
            if data["code"] != "Ok":
                raise RouteUnavailable(data["code"])
            route = data["routes"][0]
            points = tuple(GeoPoint(lat, lng) for lng, lat in route["geometry"]["coordinates"])
            if len(points) < 2:
                raise RouteUnavailable("empty route")
            return Route(points, float(route["duration"]), False)
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as error:
            raise RouteUnavailable(str(error)) from error


class FallbackRouteProvider(RouteProvider):
    """Tries the primary provider and quietly falls back to the backup one."""

    def __init__(self, primary: RouteProvider, backup: RouteProvider):
        self._primary = primary
        self._backup = backup

    def build(self, start: GeoPoint, end: GeoPoint) -> Route:
        try:
            return self._primary.build(start, end)
        except RouteUnavailable:
            return self._backup.build(start, end)


class OsrmWithFallback(RouteProvider):
    """The provider the app uses: OSRM with its own short-lived HTTP client, else a straight line."""

    def build(self, start: GeoPoint, end: GeoPoint) -> Route:
        with httpx.Client() as client:
            provider = FallbackRouteProvider(
                OsrmRouteAdapter(get_settings().osrm_url, client), StraightLineRouteProvider()
            )
            return provider.build(start, end)
