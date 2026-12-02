from decimal import Decimal

from app.domain.geo import GeoPoint, distance_km
from app.domain.money import money


def test_money_rounds_half_up():
    assert money("1.005") == Decimal("1.01")


def test_distance_between_lviv_points():
    distance = distance_km(GeoPoint(49.8397, 24.0297), GeoPoint(49.8355, 24.0144))
    assert 1.1 < distance < 1.3


def test_distance_to_same_point_is_zero():
    point = GeoPoint(49.8397, 24.0297)
    assert distance_km(point, point) == 0
