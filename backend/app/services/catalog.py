from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Select, false, func, select
from sqlalchemy.orm import Session

from app.domain.delivery import travel_minutes
from app.domain.errors import NotFoundError
from app.domain.geo import GeoPoint, distance_km
from app.domain.money import money
from app.infrastructure.models import (
    CuisineRow,
    DishRow,
    FavoriteRow,
    RestaurantRow,
    ReviewRow,
    SettingsRow,
    UserRow,
)
from app.services.settings import load_settings, tariff_from


@dataclass(frozen=True)
class CatalogFilter:
    cuisine: str | None = None
    max_price: Decimal | None = None
    max_time: int | None = None
    min_rating: float | None = None
    q: str | None = None
    point: GeoPoint | None = None
    favorites_only: bool = False


@dataclass(frozen=True)
class RestaurantSummary:
    restaurant: RestaurantRow
    cuisine: CuisineRow
    avg_price: Decimal | None
    rating: float | None
    reviews_count: int
    delivery_minutes: int
    is_favorite: bool


@dataclass(frozen=True)
class ReviewView:
    rating: int
    text: str
    author: str
    created_at: datetime


def short_name(full_name: str) -> str:
    """'Анна Коваль' -> 'Анна К.': reviews are public, so surnames are shortened."""
    parts = full_name.split()
    if len(parts) < 2:
        return full_name
    return f"{parts[0]} {parts[1][0]}."


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class CatalogService:
    def __init__(self, session: Session):
        self.session = session
        self._settings: SettingsRow | None = None

    def cuisines(self) -> list[CuisineRow]:
        return list(self.session.scalars(select(CuisineRow).order_by(CuisineRow.slug)))

    def restaurants(self, filters: CatalogFilter, user: UserRow | None) -> list[RestaurantSummary]:
        rows = self.session.execute(self._summary_query(filters, user)).all()
        summaries = [self._summary(row, filters.point) for row in rows]
        if filters.max_time is not None:
            summaries = [s for s in summaries if s.delivery_minutes <= filters.max_time]
        return summaries

    def restaurant(self, restaurant_id: int, user: UserRow | None) -> RestaurantSummary:
        query = self._summary_query(CatalogFilter(), user).where(RestaurantRow.id == restaurant_id)
        row = self.session.execute(query).first()
        if row is None:
            raise NotFoundError("Заклад не знайдено")
        return self._summary(row, None)

    def menu(self, restaurant_id: int) -> list[DishRow]:
        self._require_active(restaurant_id)
        query = (
            select(DishRow)
            .where(DishRow.restaurant_id == restaurant_id)
            # Insertion order: managers add main courses before desserts.
            .order_by(DishRow.id)
        )
        return list(self.session.scalars(query))

    def reviews(self, restaurant_id: int) -> list[ReviewView]:
        self._require_active(restaurant_id)
        query = (
            select(ReviewRow, UserRow.full_name)
            .join(UserRow, UserRow.id == ReviewRow.client_id)
            .where(ReviewRow.restaurant_id == restaurant_id)
            .order_by(ReviewRow.created_at.desc(), ReviewRow.id.desc())
            .limit(50)
        )
        return [
            ReviewView(review.rating, review.text, short_name(name), review.created_at)
            for review, name in self.session.execute(query)
        ]

    def _require_active(self, restaurant_id: int) -> None:
        restaurant = self.session.get(RestaurantRow, restaurant_id)
        if restaurant is None or not restaurant.is_active:
            raise NotFoundError("Заклад не знайдено")

    def _summary_query(self, filters: CatalogFilter, user: UserRow | None) -> Select:
        # Aggregates are computed in subqueries, so the whole catalog is a single query.
        prices = (
            select(DishRow.restaurant_id, func.avg(DishRow.price).label("avg_price"))
            .where(DishRow.is_available.is_(True))
            .group_by(DishRow.restaurant_id)
            .subquery()
        )
        ratings = (
            select(
                ReviewRow.restaurant_id,
                func.avg(ReviewRow.rating).label("rating"),
                func.count().label("reviews_count"),
            )
            .group_by(ReviewRow.restaurant_id)
            .subquery()
        )
        if user is None:
            is_favorite = false()
        else:
            is_favorite = (
                select(FavoriteRow.restaurant_id)
                .where(FavoriteRow.user_id == user.id, FavoriteRow.restaurant_id == RestaurantRow.id)
                .exists()
            )
        query = (
            select(
                RestaurantRow,
                CuisineRow,
                prices.c.avg_price,
                ratings.c.rating,
                func.coalesce(ratings.c.reviews_count, 0),
                is_favorite,
            )
            .join(CuisineRow, CuisineRow.id == RestaurantRow.cuisine_id)
            .outerjoin(prices, prices.c.restaurant_id == RestaurantRow.id)
            .outerjoin(ratings, ratings.c.restaurant_id == RestaurantRow.id)
            .where(RestaurantRow.is_active.is_(True))
            .order_by(ratings.c.rating.desc().nulls_last(), RestaurantRow.name)
        )
        if filters.favorites_only:
            query = query.where(is_favorite)
        if filters.cuisine:
            query = query.where(CuisineRow.slug == filters.cuisine)
        if filters.max_price is not None:
            query = query.where(prices.c.avg_price <= filters.max_price)
        if filters.min_rating is not None:
            query = query.where(ratings.c.rating >= filters.min_rating)
        if filters.q:
            pattern = f"%{_escape_like(filters.q.strip())}%"
            query = query.where(RestaurantRow.name.ilike(pattern, escape="\\"))
        return query

    def _summary(self, row, point: GeoPoint | None) -> RestaurantSummary:
        restaurant, cuisine, avg_price, rating, reviews_count, is_favorite = row
        return RestaurantSummary(
            restaurant=restaurant,
            cuisine=cuisine,
            avg_price=money(avg_price) if avg_price is not None else None,
            rating=round(float(rating), 1) if rating is not None else None,
            reviews_count=reviews_count,
            delivery_minutes=self._delivery_minutes(restaurant, point),
            is_favorite=is_favorite,
        )

    def _delivery_minutes(self, restaurant: RestaurantRow, point: GeoPoint | None) -> int:
        """Standard delivery time; without a point the default distance from settings is used."""
        settings = self._load_settings()
        if point is None:
            km = settings.default_distance_km
        else:
            km = distance_km(GeoPoint(restaurant.lat, restaurant.lng), point)
        return restaurant.prep_minutes + travel_minutes(tariff_from(settings), km)

    def _load_settings(self) -> SettingsRow:
        if self._settings is None:
            self._settings = load_settings(self.session)
        return self._settings
