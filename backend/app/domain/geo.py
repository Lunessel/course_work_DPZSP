from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_KM = 6371


@dataclass(frozen=True)
class GeoPoint:
    lat: float
    lng: float


def distance_km(a: GeoPoint, b: GeoPoint) -> float:
    dlat, dlng = radians(b.lat - a.lat), radians(b.lng - a.lng)
    h = sin(dlat / 2) ** 2 + cos(radians(a.lat)) * cos(radians(b.lat)) * sin(dlng / 2) ** 2
    return EARTH_RADIUS_KM * 2 * asin(sqrt(h))
