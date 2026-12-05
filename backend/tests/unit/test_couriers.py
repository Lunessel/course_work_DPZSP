import pytest

from app.domain.couriers import (
    CourierCandidate,
    LeastLoadedCourierStrategy,
    NearestCourierStrategy,
    assignment_strategy_for,
)
from app.domain.enums import AssignmentAlgorithm
from app.domain.geo import GeoPoint as P

TARGET = P(49.84, 24.03)
NEAR = CourierCandidate(1, P(49.84, 24.03), 9)
FAR = CourierCandidate(2, P(49.9, 24.2), 0)


def test_nearest():
    assert NearestCourierStrategy().choose([FAR, NEAR], TARGET) is NEAR


def test_least_loaded():
    assert LeastLoadedCourierStrategy().choose([NEAR, FAR], TARGET) is FAR


@pytest.mark.parametrize("strategy", [NearestCourierStrategy(), LeastLoadedCourierStrategy()])
def test_nobody_to_choose(strategy):
    assert strategy.choose([], TARGET) is None


def test_load_tie_prefers_nearest():
    a, b = CourierCandidate(1, P(49.9, 24.2), 1), CourierCandidate(2, TARGET, 1)
    assert LeastLoadedCourierStrategy().choose([a, b], TARGET) is b


def test_full_tie_is_stable():
    a, b = CourierCandidate(5, TARGET, 0), CourierCandidate(3, TARGET, 0)
    assert NearestCourierStrategy().choose([a, b], TARGET) is b


def test_strategy_by_admin_setting():
    assert isinstance(assignment_strategy_for(AssignmentAlgorithm.NEAREST), NearestCourierStrategy)
    assert isinstance(assignment_strategy_for(AssignmentAlgorithm.LEAST_LOADED), LeastLoadedCourierStrategy)
