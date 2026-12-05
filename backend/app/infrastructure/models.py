from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text as sql,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.domain.enums import (
    AssignmentAlgorithm,
    DeliveryType,
    OrderStatus,
    PaymentMethod,
    PaymentStatus,
    Role,
)

NAMING = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


def enum_type(enum: type[StrEnum], name: str) -> Enum:
    """VARCHAR with a CHECK constraint: easier to migrate than a native PG enum."""
    return Enum(
        enum,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=32,
        values_callable=lambda members: [m.value for m in members],
    )


def money_column(**kw) -> Mapped[Decimal]:
    return mapped_column(Numeric(10, 2), **kw)


def created_at_column() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class UserRow(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(20))
    role: Mapped[Role] = mapped_column(enum_type(Role, "role"))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=sql("true"))
    created_at: Mapped[datetime] = created_at_column()

    courier_profile: Mapped["CourierProfileRow | None"] = relationship(back_populates="user")


class CourierProfileRow(Base):
    __tablename__ = "courier_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    on_shift: Mapped[bool] = mapped_column(Boolean, server_default=sql("false"))
    shift_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lat: Mapped[float | None]
    lng: Mapped[float | None]

    user: Mapped[UserRow] = relationship(back_populates="courier_profile")


class AddressRow(Base):
    __tablename__ = "addresses"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(50))
    text: Mapped[str] = mapped_column(String(255))
    lat: Mapped[float]
    lng: Mapped[float]


class CuisineRow(Base):
    __tablename__ = "cuisines"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    slug: Mapped[str] = mapped_column(String(50), unique=True)


class RestaurantRow(Base):
    __tablename__ = "restaurants"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, server_default="")
    image_url: Mapped[str | None] = mapped_column(String(500))
    cuisine_id: Mapped[int] = mapped_column(ForeignKey("cuisines.id"), index=True)
    manager_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), unique=True
    )
    address: Mapped[str] = mapped_column(String(255))
    lat: Mapped[float]
    lng: Mapped[float]
    prep_minutes: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=sql("true"))

    cuisine: Mapped[CuisineRow] = relationship()
    manager: Mapped[UserRow | None] = relationship()
    # The database deletes dishes with the restaurant (ON DELETE CASCADE).
    dishes: Mapped[list["DishRow"]] = relationship(back_populates="restaurant", passive_deletes=True)

    __table_args__ = (CheckConstraint("prep_minutes BETWEEN 1 AND 240", name="prep_minutes"),)


class DishRow(Base):
    __tablename__ = "dishes"

    id: Mapped[int] = mapped_column(primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, server_default="")
    price: Mapped[Decimal] = money_column()
    category: Mapped[str] = mapped_column(String(50))
    image_url: Mapped[str | None] = mapped_column(String(500))
    is_available: Mapped[bool] = mapped_column(Boolean, server_default=sql("true"))

    restaurant: Mapped[RestaurantRow] = relationship(back_populates="dishes")

    __table_args__ = (CheckConstraint("price > 0", name="price_positive"),)


class OrderRow(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"), index=True)
    courier_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    status: Mapped[OrderStatus] = mapped_column(enum_type(OrderStatus, "order_status"), index=True)
    delivery_type: Mapped[DeliveryType] = mapped_column(enum_type(DeliveryType, "delivery_type"))
    payment_method: Mapped[PaymentMethod] = mapped_column(
        enum_type(PaymentMethod, "order_payment_method")
    )
    address_text: Mapped[str | None] = mapped_column(String(255))
    address_lat: Mapped[float | None]
    address_lng: Mapped[float | None]
    price_lines: Mapped[list] = mapped_column(JSONB)
    food_total: Mapped[Decimal] = money_column()
    bonus_spent: Mapped[int] = mapped_column(Integer, server_default="0")
    total: Mapped[Decimal] = money_column()
    eta_minutes: Mapped[int] = mapped_column(Integer)
    route: Mapped[list | None] = mapped_column(JSONB)
    route_approximate: Mapped[bool] = mapped_column(Boolean, server_default=sql("false"))
    route_duration_s: Mapped[float | None]
    delivering_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_column()
    idempotency_key: Mapped[str | None] = mapped_column(String(64))

    items: Mapped[list["OrderItemRow"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", order_by="OrderItemRow.id"
    )
    payment: Mapped["PaymentRow | None"] = relationship(back_populates="order")
    restaurant: Mapped[RestaurantRow] = relationship()
    client: Mapped[UserRow] = relationship(foreign_keys=[client_id])
    courier: Mapped[UserRow | None] = relationship(foreign_keys=[courier_id], viewonly=True)
    history: Mapped[list["OrderStatusHistoryRow"]] = relationship(
        order_by="OrderStatusHistoryRow.id", viewonly=True
    )
    review: Mapped["ReviewRow | None"] = relationship(viewonly=True)

    __table_args__ = (
        UniqueConstraint("client_id", "idempotency_key", name="uq_orders_client_idempotency_key"),
        # A courier carries at most one unfinished order at a time.
        Index(
            "uq_orders_active_courier",
            "courier_id",
            unique=True,
            postgresql_where=sql(
                "courier_id IS NOT NULL AND status NOT IN ('completed', 'cancelled')"
            ),
        ),
        CheckConstraint("total >= 0 AND food_total >= 0 AND bonus_spent >= 0", name="amounts"),
    )


class OrderItemRow(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    dish_id: Mapped[int] = mapped_column(ForeignKey("dishes.id"))
    name: Mapped[str] = mapped_column(String(120))
    unit_price: Mapped[Decimal] = money_column()
    quantity: Mapped[int] = mapped_column(Integer)

    order: Mapped[OrderRow] = relationship(back_populates="items")

    __table_args__ = (CheckConstraint("quantity BETWEEN 1 AND 50", name="quantity"),)


class PaymentRow(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), unique=True)
    method: Mapped[PaymentMethod] = mapped_column(enum_type(PaymentMethod, "payment_method"))
    status: Mapped[PaymentStatus] = mapped_column(enum_type(PaymentStatus, "payment_status"))
    amount: Mapped[Decimal] = money_column()
    reference: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    order: Mapped[OrderRow] = relationship(back_populates="payment")


class OrderStatusHistoryRow(Base):
    __tablename__ = "order_status_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    previous: Mapped[OrderStatus | None] = mapped_column(enum_type(OrderStatus, "previous_status"))
    status: Mapped[OrderStatus] = mapped_column(enum_type(OrderStatus, "history_status"))
    created_at: Mapped[datetime] = created_at_column()


class ReviewRow(Base):
    __tablename__ = "reviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), unique=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"), index=True)
    rating: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text, server_default="")
    created_at: Mapped[datetime] = created_at_column()

    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5", name="rating"),)


class FavoriteRow(Base):
    __tablename__ = "favorites"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    restaurant_id: Mapped[int] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), primary_key=True
    )


class LoyaltyAccountRow(Base):
    __tablename__ = "loyalty_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    balance: Mapped[int] = mapped_column(Integer, server_default="0")

    __table_args__ = (CheckConstraint("balance >= 0", name="balance"),)


class BonusKind(StrEnum):
    EARN = "earn"
    SPEND = "spend"
    REFUND = "refund"


class BonusTransactionRow(Base):
    __tablename__ = "bonus_transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"))
    amount: Mapped[int] = mapped_column(Integer)
    kind: Mapped[BonusKind] = mapped_column(enum_type(BonusKind, "bonus_kind"))
    created_at: Mapped[datetime] = created_at_column()

    # Each order earns, spends and refunds at most once.
    __table_args__ = (
        UniqueConstraint("order_id", "kind", name="uq_bonus_transactions_order_kind"),
    )


class PremiumCardRow(Base):
    __tablename__ = "premium_cards"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class NotificationRow(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    text: Mapped[str] = mapped_column(String(255))
    is_read: Mapped[bool] = mapped_column(Boolean, server_default=sql("false"))
    created_at: Mapped[datetime] = created_at_column()


class SettingsRow(Base):
    """Single row (id = 1) with the tariffs and rules the admin can change."""

    __tablename__ = "settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    base_fee: Mapped[Decimal] = money_column(server_default="40")
    per_km: Mapped[Decimal] = money_column(server_default="10")
    express_factor: Mapped[Decimal] = mapped_column(Numeric(4, 2), server_default="1.50")
    default_distance_km: Mapped[float] = mapped_column(server_default="3")
    minutes_per_km: Mapped[float] = mapped_column(server_default="4")
    express_time_factor: Mapped[float] = mapped_column(server_default="0.6")
    bonus_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default="5")
    bonus_max_share: Mapped[Decimal] = mapped_column(Numeric(3, 2), server_default="0.30")
    discount_tiers: Mapped[list] = mapped_column(
        JSONB, server_default=sql("'[[5, 3], [15, 5], [30, 10]]'::jsonb")
    )
    premium_price: Mapped[Decimal] = money_column(server_default="149")
    premium_days: Mapped[int] = mapped_column(Integer, server_default="30")
    premium_enabled: Mapped[bool] = mapped_column(Boolean, server_default=sql("true"))
    assignment_algorithm: Mapped[AssignmentAlgorithm] = mapped_column(
        enum_type(AssignmentAlgorithm, "assignment_algorithm"), server_default="nearest"
    )
    tracking_speed: Mapped[float] = mapped_column(server_default="20")

    __table_args__ = (CheckConstraint("id = 1", name="single_row"),)
