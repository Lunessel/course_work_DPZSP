"""Test data helpers. Each helper commits, so API calls in other sessions see the rows."""

from decimal import Decimal
from itertools import count

from sqlalchemy import select

from app.domain.enums import DeliveryType, OrderStatus, PaymentMethod, Role
from app.infrastructure.models import (
    AddressRow,
    LoyaltyAccountRow,
    PremiumCardRow,
    CourierProfileRow,
    CuisineRow,
    DishRow,
    OrderRow,
    RestaurantRow,
    ReviewRow,
    UserRow,
)
from app.infrastructure.security import hash_password

_ids = count(1)
PASSWORD = "Passw0rd!"
_PASSWORD_HASH = hash_password(PASSWORD)


def _save(session, row):
    session.add(row)
    try:
        session.commit()
    except Exception:
        session.rollback()
        raise
    return row


def make_user(session, role=Role.CLIENT, **kw) -> UserRow:
    n = next(_ids)
    values = dict(
        email=f"user{n}@example.com",
        password_hash=_PASSWORD_HASH,
        full_name=f"Користувач {n}",
        phone="+380500000000",
        role=role,
    )
    return _save(session, UserRow(**(values | kw)))


def make_cuisine(session, slug="italian") -> CuisineRow:
    cuisine = session.scalar(select(CuisineRow).where(CuisineRow.slug == slug))
    return cuisine or _save(session, CuisineRow(slug=slug, name=slug.title()))


def make_restaurant(session, manager=None, cuisine="italian", **kw) -> RestaurantRow:
    n = next(_ids)
    values = dict(
        name=f"Заклад {n}",
        description="",
        cuisine_id=make_cuisine(session, cuisine).id,
        manager_id=manager.id if manager else None,
        address="Львів",
        lat=49.8397,
        lng=24.0297,
        prep_minutes=20,
    )
    return _save(session, RestaurantRow(**(values | kw)))


def make_dish(session, restaurant, price="100", **kw) -> DishRow:
    n = next(_ids)
    values = dict(
        restaurant_id=restaurant.id,
        name=f"Страва {n}",
        description="",
        price=Decimal(price),
        category="Основні",
    )
    return _save(session, DishRow(**(values | kw)))


def make_courier(session, on_shift=True, lat=49.8397, lng=24.0297, **kw) -> UserRow:
    user = make_user(session, role=Role.COURIER, **kw)
    _save(session, CourierProfileRow(user_id=user.id, on_shift=on_shift, lat=lat, lng=lng))
    return user


def make_order(session, client, restaurant, status=OrderStatus.NEW, **kw) -> OrderRow:
    values = dict(
        client_id=client.id,
        restaurant_id=restaurant.id,
        status=status,
        delivery_type=DeliveryType.STANDARD,
        payment_method=PaymentMethod.CASH,
        address_text="Львів, вул. Тестова, 1",
        address_lat=49.84,
        address_lng=24.03,
        price_lines=[],
        food_total=Decimal("0"),
        total=Decimal("0"),
        eta_minutes=30,
    )
    return _save(session, OrderRow(**(values | kw)))


def make_review(session, client, restaurant, rating=5, text="Смачно") -> ReviewRow:
    order = make_order(session, client, restaurant, status=OrderStatus.COMPLETED)
    return _save(
        session,
        ReviewRow(
            order_id=order.id, client_id=client.id, restaurant_id=restaurant.id, rating=rating, text=text
        ),
    )


def make_address(session, user, lat=49.8397, lng=24.0297, **kw) -> AddressRow:
    values = dict(user_id=user.id, label="Дім", text="Львів, вул. Тестова, 1", lat=lat, lng=lng)
    return _save(session, AddressRow(**(values | kw)))


def set_bonus_balance(session, user, balance: int) -> LoyaltyAccountRow:
    account = session.scalar(select(LoyaltyAccountRow).where(LoyaltyAccountRow.user_id == user.id))
    if account is None:
        account = LoyaltyAccountRow(user_id=user.id)
    account.balance = balance
    return _save(session, account)


def give_premium(session, user, days=30) -> PremiumCardRow:
    from datetime import UTC, datetime, timedelta

    return _save(
        session, PremiumCardRow(user_id=user.id, expires_at=datetime.now(UTC) + timedelta(days=days))
    )
