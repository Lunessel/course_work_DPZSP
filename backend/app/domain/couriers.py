"""Choosing a courier for an order (GoF Strategy).

The dispatcher collects free couriers on shift and asks the strategy picked by
the admin to choose one. Adding a rule (say, "best rated") is a new strategy
class; the dispatcher does not change.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.domain.enums import AssignmentAlgorithm
from app.domain.geo import GeoPoint, distance_km


@dataclass(frozen=True)
class CourierCandidate:
    id: int
    point: GeoPoint
    deliveries_in_shift: int


class CourierAssignmentStrategy(ABC):
    @abstractmethod
    def choose(self, candidates: list[CourierCandidate], target: GeoPoint) -> CourierCandidate | None:
        """Returns the courier to send to `target` (the restaurant), or None if there is nobody."""


class NearestCourierStrategy(CourierAssignmentStrategy):
    def choose(self, candidates: list[CourierCandidate], target: GeoPoint) -> CourierCandidate | None:
        return min(candidates, key=lambda c: (distance_km(c.point, target), c.id), default=None)


class LeastLoadedCourierStrategy(CourierAssignmentStrategy):
    """Spreads work evenly: fewest deliveries this shift, then the nearest."""

    def choose(self, candidates: list[CourierCandidate], target: GeoPoint) -> CourierCandidate | None:
        return min(
            candidates,
            key=lambda c: (c.deliveries_in_shift, distance_km(c.point, target), c.id),
            default=None,
        )


_STRATEGIES: dict[AssignmentAlgorithm, type[CourierAssignmentStrategy]] = {
    AssignmentAlgorithm.NEAREST: NearestCourierStrategy,
    AssignmentAlgorithm.LEAST_LOADED: LeastLoadedCourierStrategy,
}


def assignment_strategy_for(algorithm: AssignmentAlgorithm) -> CourierAssignmentStrategy:
    return _STRATEGIES[algorithm]()
