from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, EmailStr, Field, StringConstraints, field_validator

from app.api.schemas.auth import FullName, Password, Phone
from app.api.schemas.orders import OrderOut
from app.domain.enums import AssignmentAlgorithm, Role
from app.domain.money import money
from app.infrastructure.models import CuisineRow, OrderRow, RestaurantRow, SettingsRow, UserRow
from app.services.admin import CuisineData, NewUser, RestaurantData, SettingsData, UserChange, UserView

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Url = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500, pattern=r"^https?://\S+$")]
Money = Annotated[Decimal, Field(ge=0, le=100_000, decimal_places=2), AfterValidator(money)]


class PersonOut(BaseModel):
    id: int
    full_name: str
    email: str

    @classmethod
    def of(cls, user: UserRow | None) -> "PersonOut | None":
        return None if user is None else cls(id=user.id, full_name=user.full_name, email=user.email)


# --- cuisines ----------------------------------------------------------------------


class CuisineIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
    slug: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=50)]

    def to_data(self) -> CuisineData:
        return CuisineData(name=self.name, slug=self.slug)


class AdminCuisineOut(BaseModel):
    id: int
    name: str
    slug: str

    @classmethod
    def from_row(cls, row: CuisineRow) -> "AdminCuisineOut":
        return cls(id=row.id, name=row.name, slug=row.slug)


# --- restaurants -------------------------------------------------------------------


class RestaurantIn(BaseModel):
    name: Name
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""
    image_url: Url | None = None
    cuisine_id: int
    manager_id: int | None = None
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    lat: Annotated[float, Field(ge=-90, le=90)]
    lng: Annotated[float, Field(ge=-180, le=180)]
    prep_minutes: Annotated[int, Field(ge=1, le=240)]
    is_active: bool = True

    def to_data(self) -> RestaurantData:
        return RestaurantData(**self.model_dump())


class AdminRestaurantOut(BaseModel):
    id: int
    name: str
    description: str
    image_url: str | None
    cuisine: AdminCuisineOut
    manager: PersonOut | None
    address: str
    lat: float
    lng: float
    prep_minutes: int
    is_active: bool

    @classmethod
    def from_row(cls, row: RestaurantRow) -> "AdminRestaurantOut":
        return cls(
            id=row.id,
            name=row.name,
            description=row.description,
            image_url=row.image_url,
            cuisine=AdminCuisineOut.from_row(row.cuisine),
            manager=PersonOut.of(row.manager),
            address=row.address,
            lat=row.lat,
            lng=row.lng,
            prep_minutes=row.prep_minutes,
            is_active=row.is_active,
        )


class RestaurantDeletedOut(BaseModel):
    deleted: bool  # False: the restaurant has orders, so it was only deactivated


# --- users -------------------------------------------------------------------------


class UserCreateIn(BaseModel):
    email: EmailStr
    password: Password
    full_name: FullName
    phone: Phone
    role: Role

    def to_data(self) -> NewUser:
        return NewUser(**self.model_dump())


class UserPatchIn(BaseModel):
    role: Role | None = None
    is_active: bool | None = None
    full_name: FullName | None = None
    phone: Phone | None = None

    def to_change(self) -> UserChange:
        return UserChange(**self.model_dump())


class RestaurantRefOut(BaseModel):
    id: int
    name: str


class CourierStateOut(BaseModel):
    on_shift: bool
    active_order_id: int | None


class AdminUserOut(BaseModel):
    id: int
    email: str
    full_name: str
    phone: str
    role: Role
    is_active: bool
    created_at: datetime
    restaurant: RestaurantRefOut | None
    courier: CourierStateOut | None

    @classmethod
    def from_view(cls, view: UserView) -> "AdminUserOut":
        u, r = view.user, view.restaurant
        return cls(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            phone=u.phone,
            role=u.role,
            is_active=u.is_active,
            created_at=u.created_at,
            restaurant=None if r is None else RestaurantRefOut(id=r.id, name=r.name),
            courier=None
            if view.on_shift is None
            else CourierStateOut(on_shift=view.on_shift, active_order_id=view.active_order_id),
        )


# --- orders ------------------------------------------------------------------------


class AdminOrderOut(OrderOut):
    client: PersonOut
    courier: PersonOut | None

    @classmethod
    def from_row(cls, row: OrderRow) -> "AdminOrderOut":
        base = OrderOut.from_row(row).model_dump()
        return cls(**base, client=PersonOut.of(row.client), courier=PersonOut.of(row.courier))


class CourierAssignIn(BaseModel):
    courier_id: int


# --- settings ----------------------------------------------------------------------


class SettingsIO(BaseModel):
    base_fee: Money
    per_km: Money
    express_factor: Annotated[Decimal, Field(ge=1, le=10, decimal_places=2)]
    default_distance_km: Annotated[float, Field(gt=0, le=100)]
    minutes_per_km: Annotated[float, Field(gt=0, le=60)]
    express_time_factor: Annotated[float, Field(gt=0, le=1)]
    bonus_percent: Annotated[Decimal, Field(ge=0, le=100, decimal_places=2)]
    bonus_max_share: Annotated[Decimal, Field(ge=0, le=1, decimal_places=2)]
    # [[completed orders, discount percent], ...], ascending by orders.
    discount_tiers: Annotated[
        list[tuple[Annotated[int, Field(ge=1, le=10_000)], Annotated[Decimal, Field(gt=0, le=100)]]],
        Field(max_length=10),
    ]
    premium_price: Annotated[Decimal, Field(gt=0, le=100_000, decimal_places=2), AfterValidator(money)]
    premium_days: Annotated[int, Field(ge=1, le=365)]
    premium_enabled: bool
    assignment_algorithm: AssignmentAlgorithm
    tracking_speed: Annotated[float, Field(gt=0, le=1000)]

    @field_validator("discount_tiers")
    @classmethod
    def tiers_ascending(cls, tiers):
        orders = [n for n, _ in tiers]
        if orders != sorted(set(orders)):
            raise ValueError("Пороги знижок мають зростати без повторів")
        return tiers

    @classmethod
    def from_row(cls, row: SettingsRow) -> "SettingsIO":
        values = {name: getattr(row, name) for name in cls.model_fields}
        values["discount_tiers"] = [(int(n), Decimal(str(p))) for n, p in row.discount_tiers]
        return cls(**values)

    def to_data(self) -> SettingsData:
        values = self.model_dump()
        # Stored as plain JSON numbers, like the initial [[5, 3], [15, 5], [30, 10]].
        values["discount_tiers"] = [[n, int(p) if p == p.to_integral_value() else float(p)] for n, p in self.discount_tiers]
        return SettingsData(**values)
