"""Where the courier is now: computed from the stored route and the time since pick-up.

No background job moves the courier; the position is derived on each request,
sped up by the admin's `tracking_speed` so a demo delivery takes a minute or two.
"""

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.domain.enums import OrderStatus, Role
from app.domain.errors import NotFoundError
from app.domain.geo import GeoPoint
from app.domain.routing import Route, position_at
from app.infrastructure.models import OrderRow, RestaurantRow, UserRow
from app.services.settings import load_settings


@dataclass(frozen=True)
class Tracking:
    status: OrderStatus
    restaurant: GeoPoint
    destination: GeoPoint | None
    route: tuple[GeoPoint, ...] | None
    approximate: bool
    position: GeoPoint | None
    progress: float | None
    eta_seconds: int | None


class TrackingService:
    def __init__(self, session: Session):
        self.session = session

    def track(self, user: UserRow, order_id: int, now: datetime | None = None) -> Tracking:
        row = self.session.get(OrderRow, order_id, populate_existing=True)
        if row is None or not self._may_see(user, row):
            raise NotFoundError("Замовлення не знайдено")
        restaurant = self.session.get(RestaurantRow, row.restaurant_id)
        destination = None
        if row.address_lat is not None and row.address_lng is not None:
            destination = GeoPoint(row.address_lat, row.address_lng)
        tracking = Tracking(
            status=OrderStatus(row.status),
            restaurant=GeoPoint(restaurant.lat, restaurant.lng),
            destination=destination,
            route=None,
            approximate=False,
            position=None,
            progress=None,
            eta_seconds=None,
        )
        # Before pick-up there is nothing to show on the road.
        if row.route is None or row.status not in (OrderStatus.DELIVERING, OrderStatus.COMPLETED):
            return tracking

        route = Route(
            tuple(GeoPoint(lat, lng) for lat, lng in row.route),
            row.route_duration_s or 0,
            row.route_approximate,
        )
        if row.status is OrderStatus.COMPLETED:
            position, progress, eta = route.points[-1], 1.0, 0
        else:
            speed = load_settings(self.session).tracking_speed
            elapsed = ((now or datetime.now(UTC)) - row.delivering_started_at).total_seconds()
            position, progress = position_at(route, elapsed, speed)
            eta = round(max(0.0, route.duration_s * (1 - progress)) / speed)
        return Tracking(
            status=tracking.status,
            restaurant=tracking.restaurant,
            destination=destination,
            route=route.points,
            approximate=route.approximate,
            position=position,
            progress=progress,
            eta_seconds=eta,
        )

    @staticmethod
    def _may_see(user: UserRow, row: OrderRow) -> bool:
        role = Role(user.role)
        return (
            role is Role.ADMIN
            or (role is Role.CLIENT and row.client_id == user.id)
            or (role is Role.COURIER and row.courier_id == user.id)
        )
