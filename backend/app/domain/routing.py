"""Delivery routes and the courier's simulated position.

`RouteProvider` is the interface the app needs. A real routing service (OSRM)
speaks its own language, so it is plugged in through an adapter that lives in
the infrastructure layer (GoF Adapter, see `infrastructure/osrm.py`).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.domain.geo import GeoPoint, distance_km


@dataclass(frozen=True)
class Route:
    points: tuple[GeoPoint, ...]
    duration_s: float
    approximate: bool  # True: a straight line, not a road route


class RouteUnavailable(Exception):
    pass


class RouteProvider(ABC):
    @abstractmethod
    def build(self, start: GeoPoint, end: GeoPoint) -> Route:
        """Raises RouteUnavailable if no route can be built."""


class StraightLineRouteProvider(RouteProvider):
    KMH = 25

    def build(self, start: GeoPoint, end: GeoPoint) -> Route:
        return Route((start, end), distance_km(start, end) / self.KMH * 3600, True)


def position_at(route: Route, elapsed_s: float, speed: float) -> tuple[GeoPoint, float]:
    """Where the courier is after `elapsed_s` seconds; `speed` makes the demo faster than life.

    Returns the point and the progress from 0 to 1.
    """
    points = route.points
    lengths = [distance_km(a, b) for a, b in zip(points, points[1:])]
    total = sum(lengths)
    if total == 0 or route.duration_s <= 0:
        return points[-1], 1.0
    progress = min(1.0, max(0.0, elapsed_s * speed / route.duration_s))
    if progress == 1.0:
        return points[-1], 1.0
    left = total * progress
    for a, b, length in zip(points, points[1:], lengths):
        if length > 0 and left <= length:
            k = left / length
            return GeoPoint(a.lat + (b.lat - a.lat) * k, a.lng + (b.lng - a.lng) * k), progress
        left -= length
    return points[-1], progress
