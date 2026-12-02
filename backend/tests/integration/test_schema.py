import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.domain.enums import OrderStatus, Role
from app.infrastructure import seed
from app.infrastructure.models import CuisineRow, DishRow, RestaurantRow, SettingsRow, UserRow
from tests.factories import make_courier, make_order, make_restaurant, make_user


def counts(session):
    return tuple(
        session.query(model).count() for model in (UserRow, CuisineRow, RestaurantRow, DishRow)
    )


def test_courier_cannot_have_two_active_orders(session):
    client, restaurant, courier = make_user(session), make_restaurant(session), make_courier(session)
    make_order(session, client, restaurant, courier_id=courier.id, status=OrderStatus.COMPLETED)
    make_order(session, client, restaurant, courier_id=courier.id, status=OrderStatus.ACCEPTED)
    with pytest.raises(IntegrityError):
        make_order(session, client, restaurant, courier_id=courier.id, status=OrderStatus.READY)


def test_unknown_enum_value_is_rejected(session):
    with pytest.raises(IntegrityError):
        make_user(session, role="superuser")


def test_settings_row_has_defaults(session):
    settings = session.scalars(select(SettingsRow)).one()
    assert settings.assignment_algorithm == "nearest"
    assert settings.discount_tiers == []


def test_seed_is_idempotent(session):
    seed.run(session)
    first = counts(session)
    seed.run(session)
    assert counts(session) == first
    assert {user.role for user in session.scalars(select(UserRow))} == set(Role)
    for restaurant in session.scalars(select(RestaurantRow)):
        assert restaurant.manager_id is not None
        assert len(restaurant.dishes) >= 5
