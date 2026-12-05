"""Admin use cases: restaurants, cuisines, users and roles, all orders, settings."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal

from sqlalchemy import exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.domain.enums import AssignmentAlgorithm, OrderStatus, Role
from app.domain.errors import ConflictError, NotFoundError, ValidationError
from app.infrastructure.models import (
    CourierProfileRow,
    CuisineRow,
    LoyaltyAccountRow,
    OrderRow,
    RestaurantRow,
    SettingsRow,
    UserRow,
)
from app.infrastructure.security import hash_password
from app.infrastructure.unit_of_work import unit_of_work
from app.services.dispatch import FINISHED, DispatchService, dispatch_lock
from app.services.orders import _LOAD
from app.services.settings import load_settings

# --- input data ---------------------------------------------------------------------


@dataclass(frozen=True)
class CuisineData:
    name: str
    slug: str


@dataclass(frozen=True)
class RestaurantData:
    name: str
    description: str
    image_url: str | None
    cuisine_id: int
    manager_id: int | None
    address: str
    lat: float
    lng: float
    prep_minutes: int
    is_active: bool


@dataclass(frozen=True)
class NewUser:
    email: str
    password: str
    full_name: str
    phone: str
    role: Role


@dataclass(frozen=True)
class UserChange:
    """Only the fields that are not None change."""

    role: Role | None = None
    is_active: bool | None = None
    full_name: str | None = None
    phone: str | None = None


@dataclass(frozen=True)
class SettingsData:
    base_fee: Decimal
    per_km: Decimal
    express_factor: Decimal
    default_distance_km: float
    minutes_per_km: float
    express_time_factor: float
    bonus_percent: Decimal
    bonus_max_share: Decimal
    discount_tiers: list[list]
    premium_price: Decimal
    premium_days: int
    premium_enabled: bool
    assignment_algorithm: AssignmentAlgorithm
    tracking_speed: float


# --- read models -------------------------------------------------------------------


@dataclass(frozen=True)
class UserView:
    user: UserRow
    restaurant: RestaurantRow | None
    on_shift: bool | None  # None: not a courier
    active_order_id: int | None



class CuisineAdmin:
    def __init__(self, session: Session):
        self.session = session

    def list(self) -> list[CuisineRow]:
        return list(self.session.scalars(select(CuisineRow).order_by(CuisineRow.name)))

    def create(self, data: CuisineData) -> CuisineRow:
        cuisine = CuisineRow(**asdict(data))
        self._save(lambda: self.session.add(cuisine))
        return cuisine

    def update(self, cuisine_id: int, data: CuisineData) -> CuisineRow:
        cuisine = self._get(cuisine_id)

        def change():
            cuisine.name, cuisine.slug = data.name, data.slug

        self._save(change)
        return cuisine

    def delete(self, cuisine_id: int) -> None:
        cuisine = self._get(cuisine_id)
        if self.session.scalar(select(exists().where(RestaurantRow.cuisine_id == cuisine.id))):
            raise ConflictError("Кухню використовують заклади", code="cuisine_in_use")
        with unit_of_work(self.session):
            self.session.delete(cuisine)

    def _save(self, change) -> None:
        try:
            with unit_of_work(self.session):
                change()
                self.session.flush()
        except IntegrityError as error:
            raise ConflictError("Кухня з такою назвою або кодом вже є", code="cuisine_exists") from error

    def _get(self, cuisine_id: int) -> CuisineRow:
        cuisine = self.session.get(CuisineRow, cuisine_id)
        if cuisine is None:
            raise NotFoundError("Кухню не знайдено")
        return cuisine


class RestaurantAdmin:
    def __init__(self, session: Session):
        self.session = session

    def list(self) -> list[RestaurantRow]:
        query = select(RestaurantRow).options(*self._load()).order_by(RestaurantRow.name, RestaurantRow.id)
        return list(self.session.scalars(query))

    def create(self, data: RestaurantData) -> RestaurantRow:
        self._check(data, restaurant_id=None)
        restaurant = RestaurantRow(**asdict(data))
        self._save(lambda: self.session.add(restaurant))
        return self.get(restaurant.id)

    def update(self, restaurant_id: int, data: RestaurantData) -> RestaurantRow:
        restaurant = self.get(restaurant_id)
        self._check(data, restaurant_id=restaurant.id)

        def change():
            for key, value in asdict(data).items():
                setattr(restaurant, key, value)

        self._save(change)
        return self.get(restaurant.id)

    def delete(self, restaurant_id: int) -> bool:
        """Deletes a restaurant; one with orders is only deactivated. Returns True if deleted."""
        restaurant = self.get(restaurant_id)
        has_orders = self.session.scalar(select(exists().where(OrderRow.restaurant_id == restaurant.id)))
        with unit_of_work(self.session):
            if has_orders:
                restaurant.is_active = False
            else:
                self.session.delete(restaurant)
        return not has_orders

    def get(self, restaurant_id: int) -> RestaurantRow:
        query = select(RestaurantRow).options(*self._load()).where(RestaurantRow.id == restaurant_id)
        restaurant = self.session.scalar(query.execution_options(populate_existing=True))
        if restaurant is None:
            raise NotFoundError("Заклад не знайдено")
        return restaurant

    def _check(self, data: RestaurantData, restaurant_id: int | None) -> None:
        if self.session.get(CuisineRow, data.cuisine_id) is None:
            raise ValidationError("Такої кухні немає", code="unknown_cuisine")
        if data.manager_id is None:
            return
        manager = self.session.get(UserRow, data.manager_id)
        if manager is None or manager.role is not Role.MANAGER:
            raise ConflictError("Керувати закладом може лише користувач з роллю менеджера", code="not_a_manager")
        other = self.session.scalar(
            select(RestaurantRow.id).where(RestaurantRow.manager_id == manager.id, RestaurantRow.id != restaurant_id)
        )
        if other is not None:
            raise ConflictError("Цей менеджер уже керує іншим закладом", code="manager_taken")

    def _save(self, change) -> None:
        try:
            with unit_of_work(self.session):
                change()
                self.session.flush()
        except IntegrityError as error:  # the same manager given to two restaurants at once
            raise ConflictError("Цей менеджер уже керує іншим закладом", code="manager_taken") from error

    @staticmethod
    def _load():
        return (selectinload(RestaurantRow.cuisine), selectinload(RestaurantRow.manager))


class UserAdmin:
    def __init__(self, session: Session):
        self.session = session

    def list(self, role: Role | None = None, q: str | None = None) -> list[UserView]:
        query = select(UserRow).order_by(UserRow.role, UserRow.full_name, UserRow.id)
        if role is not None:
            query = query.where(UserRow.role == role)
        if q and q.strip():
            pattern = f"%{q.strip().lower()}%"
            query = query.where(or_(func.lower(UserRow.full_name).like(pattern), UserRow.email.like(pattern)))
        return self._views(list(self.session.scalars(query.limit(500))))

    def create(self, data: NewUser) -> UserView:
        email = data.email.strip().lower()
        if self.session.scalar(select(UserRow.id).where(UserRow.email == email)) is not None:
            raise ConflictError("Користувач з таким email вже існує", code="email_taken")
        user = UserRow(
            email=email,
            password_hash=hash_password(data.password),
            full_name=data.full_name.strip(),
            phone=data.phone.strip(),
            role=data.role,
        )
        try:
            with unit_of_work(self.session):
                self.session.add(user)
                self.session.flush()
                self._prepare_role(user)
        except IntegrityError as error:
            raise ConflictError("Користувач з таким email вже існує", code="email_taken") from error
        return self.view(user.id)

    def update(self, admin: UserRow, user_id: int, change: UserChange) -> UserView:
        with unit_of_work(self.session):
            # Role and activity decide who may get an order, so they change under the dispatch lock.
            dispatch_lock(self.session)
            user = self.session.scalar(
                select(UserRow).where(UserRow.id == user_id).execution_options(populate_existing=True)
            )
            if user is None:
                raise NotFoundError("Користувача не знайдено")
            leaves_role = change.role is not None and change.role is not user.role
            deactivates = change.is_active is False and user.is_active
            if user.id == admin.id and (leaves_role or deactivates):
                raise ConflictError("Не можна забрати доступ у самого себе", code="own_access")
            busy = user.role is Role.COURIER and DispatchService(self.session).active_order_id(user.id) is not None
            if busy and (leaves_role or deactivates):
                raise ConflictError("У кур'єра є незавершене замовлення", code="courier_busy")
            # A deactivated manager keeps the restaurant; changing the role would orphan it.
            if leaves_role and user.role is Role.MANAGER and self._restaurant_of(user.id) is not None:
                raise ConflictError(
                    "Спершу призначте закладу іншого менеджера", code="manager_has_restaurant"
                )
            for key in ("full_name", "phone", "is_active", "role"):
                value = getattr(change, key)
                if value is not None:
                    setattr(user, key, value)
            self.session.flush()
            self._prepare_role(user)
        return self.view(user_id)

    def view(self, user_id: int) -> UserView:
        user = self.session.get(UserRow, user_id)
        if user is None:
            raise NotFoundError("Користувача не знайдено")
        return self._views([user])[0]

    def _prepare_role(self, user: UserRow) -> None:
        """A courier needs a profile and can be on shift only while active; a client needs a bonus account."""
        profile = self.session.scalar(select(CourierProfileRow).where(CourierProfileRow.user_id == user.id))
        if user.role is Role.COURIER and profile is None:
            self.session.add(CourierProfileRow(user_id=user.id))
        elif profile is not None and (user.role is not Role.COURIER or not user.is_active):
            profile.on_shift = False
        if user.role is Role.CLIENT and self.session.scalar(
            select(LoyaltyAccountRow.id).where(LoyaltyAccountRow.user_id == user.id)
        ) is None:
            self.session.add(LoyaltyAccountRow(user_id=user.id))
        self.session.flush()

    def _restaurant_of(self, user_id: int) -> RestaurantRow | None:
        return self.session.scalar(select(RestaurantRow).where(RestaurantRow.manager_id == user_id))

    def _views(self, users: list[UserRow]) -> list[UserView]:
        ids = [u.id for u in users]
        restaurants = {
            r.manager_id: r for r in self.session.scalars(select(RestaurantRow).where(RestaurantRow.manager_id.in_(ids)))
        }
        shifts = dict(
            self.session.execute(
                select(CourierProfileRow.user_id, CourierProfileRow.on_shift).where(CourierProfileRow.user_id.in_(ids))
            ).all()
        )
        active = dict(
            self.session.execute(
                select(OrderRow.courier_id, OrderRow.id).where(
                    OrderRow.courier_id.in_(ids), OrderRow.status.not_in(FINISHED)
                )
            ).all()
        )
        return [
            UserView(
                user=u,
                restaurant=restaurants.get(u.id),
                on_shift=shifts.get(u.id, False) if u.role is Role.COURIER else None,
                active_order_id=active.get(u.id),
            )
            for u in users
        ]


class OrderAdmin:
    def __init__(self, session: Session):
        self.session = session

    def list(self, status: OrderStatus | None = None, limit: int = 200) -> list[OrderRow]:
        query = (
            select(OrderRow)
            .options(*_LOAD, selectinload(OrderRow.client), selectinload(OrderRow.courier))
            .order_by(OrderRow.created_at.desc(), OrderRow.id.desc())
            .limit(limit)
        )
        if status is not None:
            query = query.where(OrderRow.status == status)
        return list(self.session.scalars(query))

    def get(self, order_id: int) -> OrderRow:
        query = (
            select(OrderRow)
            .options(*_LOAD, selectinload(OrderRow.client), selectinload(OrderRow.courier))
            .where(OrderRow.id == order_id)
            .execution_options(populate_existing=True)
        )
        row = self.session.scalar(query)
        if row is None:
            raise NotFoundError("Замовлення не знайдено")
        return row

    def reassign(self, order_id: int, courier_id: int) -> OrderRow:
        DispatchService(self.session).reassign(order_id, courier_id)
        return self.get(order_id)


class SettingsAdmin:
    def __init__(self, session: Session):
        self.session = session

    def get(self) -> SettingsRow:
        return load_settings(self.session)

    def update(self, data: SettingsData) -> SettingsRow:
        with unit_of_work(self.session):
            # The algorithm is read by the dispatcher, so it changes under the same lock.
            dispatch_lock(self.session)
            settings = self.session.scalar(
                select(SettingsRow).where(SettingsRow.id == 1).with_for_update()
            ) or load_settings(self.session)
            for key, value in asdict(data).items():
                setattr(settings, key, value)
        return settings
