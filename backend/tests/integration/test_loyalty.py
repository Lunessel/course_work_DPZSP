import threading
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select, text

from app.domain.enums import DeliveryType, OrderStatus, PaymentMethod
from app.infrastructure.db import SessionLocal
from app.infrastructure.models import (
    BonusKind,
    BonusTransactionRow,
    LoyaltyAccountRow,
    PremiumCardRow,
    SettingsRow,
)
from app.infrastructure.repositories import OrderRepository
from app.services.checkout import CartItem, CheckoutService, PlaceOrderRequest
from app.services.loyalty import LoyaltyService
from tests.factories import give_premium, make_order, set_bonus_balance
from tests.integration.world import OK_CARD

DECLINED = "4000 0000 0000 0002"


@pytest.fixture
def loyalty_on(session):
    """The working values from the migration (the test fixture turns loyalty off by default)."""
    settings = session.get(SettingsRow, 1)
    settings.bonus_percent = Decimal(5)
    settings.bonus_max_share = Decimal("0.30")
    settings.discount_tiers = [[5, 3], [15, 5], [30, 10]]
    settings.premium_enabled = True
    session.commit()
    return settings


def balance(session, user) -> int:
    session.expire_all()
    return session.scalar(select(LoyaltyAccountRow.balance).where(LoyaltyAccountRow.user_id == user.id)) or 0


def transactions(session, user) -> list[tuple[BonusKind, int]]:
    session.expire_all()
    rows = session.scalars(
        select(BonusTransactionRow).where(BonusTransactionRow.user_id == user.id).order_by(BonusTransactionRow.id)
    )
    return [(r.kind, r.amount) for r in rows]


def complete(world, order_id):
    for action in ("accept", "prepare", "ready", "hand-over"):
        assert world.act(order_id, action).status_code == 200


def test_completed_order_earns_bonus_once(world, session, loyalty_on):
    order_id = world.place()  # 2 x 150 = 300 food
    complete(world, order_id)
    assert balance(session, world.client_user) == 15  # 5% of 300

    order = OrderRepository(session).get(order_id)
    assert LoyaltyService(session).earn(order) == 0  # a repeated event changes nothing
    assert transactions(session, world.client_user) == [(BonusKind.EARN, 15)]


def test_bonus_is_earned_on_food_after_points(world, session, loyalty_on):
    set_bonus_balance(session, world.client_user, 100)
    body = {
        "restaurant_id": world.restaurant.id,
        "items": [{"dish_id": world.dish.id, "quantity": 2}],
        "delivery_type": "pickup",
        "payment_method": "cash",
        "bonus_points": 90,  # the 30% limit of 300
    }
    order_id = world.client.post("/api/v1/orders", json=body).json()["id"]
    complete(world, order_id)
    assert balance(session, world.client_user) == 10 + 10  # 100 - 90 + 5% of 210


def test_cancel_returns_spent_points(world, session, loyalty_on):
    set_bonus_balance(session, world.client_user, 100)
    body = {
        "restaurant_id": world.restaurant.id,
        "items": [{"dish_id": world.dish.id, "quantity": 2}],
        "delivery_type": "pickup",
        "payment_method": "cash",
        "bonus_points": 50,
    }
    order_id = world.client.post("/api/v1/orders", json=body).json()["id"]
    assert balance(session, world.client_user) == 50

    assert world.client.post(f"/api/v1/orders/{order_id}/cancel").status_code == 200
    assert balance(session, world.client_user) == 100
    assert transactions(session, world.client_user) == [(BonusKind.SPEND, -50), (BonusKind.REFUND, 50)]


def test_rejected_order_returns_points_too(world, session, loyalty_on):
    set_bonus_balance(session, world.client_user, 40)
    body = {
        "restaurant_id": world.restaurant.id,
        "items": [{"dish_id": world.dish.id, "quantity": 1}],
        "delivery_type": "pickup",
        "payment_method": "cash",
        "bonus_points": 40,
    }
    order_id = world.client.post("/api/v1/orders", json=body).json()["id"]
    world.act(order_id, "reject")
    assert balance(session, world.client_user) == 40


def test_parallel_checkouts_cannot_spend_one_balance_twice(world, session, loyalty_on):
    set_bonus_balance(session, world.client_user, 60)
    request = PlaceOrderRequest(
        restaurant_id=world.restaurant.id,
        items=[CartItem(world.dish.id, 2)],
        delivery_type=DeliveryType.PICKUP,
        payment_method=PaymentMethod.CASH,
        bonus_points=60,
    )
    barrier, outcomes = threading.Barrier(2), []

    def place():
        with SessionLocal() as db:
            user = db.merge(world.client_user)
            barrier.wait()
            try:
                CheckoutService(db).place(user, request)
                outcomes.append("ok")
            except Exception as error:  # noqa: BLE001 - the loser must be refused
                outcomes.append(getattr(error, "code", repr(error)))

    threads = [threading.Thread(target=place) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(outcomes) == ["not_enough_bonus", "ok"]
    assert balance(session, world.client_user) == 0


def test_discount_after_five_completed_orders(world, session, loyalty_on):
    for _ in range(5):
        make_order(session, world.client_user, world.restaurant, status=OrderStatus.COMPLETED)
    quote = world.client.post(
        "/api/v1/orders/quote",
        json={
            "restaurant_id": world.restaurant.id,
            "items": [{"dish_id": world.dish.id, "quantity": 2}],
            "delivery_type": "pickup",
        },
    ).json()
    assert {"kind": "discount", "label": "Знижка постійного клієнта 3%", "amount": "-9.00"} in quote["lines"]

    summary = world.client.get("/api/v1/me/loyalty").json()
    assert summary["completed_orders"] == 5 and summary["discount_percent"] == "3"
    assert summary["next_tier"] == {"orders": 15, "percent": "5"}


# --- premium ------------------------------------------------------------------


def premium_card(session, user):
    session.expire_all()
    return session.scalar(select(PremiumCardRow).where(PremiumCardRow.user_id == user.id))


def test_buy_premium_and_extend_it(world, session, loyalty_on):
    first = world.client.post("/api/v1/me/premium", json={"card_number": OK_CARD})
    assert first.status_code == 200, first.text
    assert first.json()["active"] is True
    expires = premium_card(session, world.client_user).expires_at
    assert timedelta(days=29) < expires - datetime.now(UTC) <= timedelta(days=30)

    world.client.post("/api/v1/me/premium", json={"card_number": OK_CARD})
    extended = premium_card(session, world.client_user).expires_at
    assert extended - expires == timedelta(days=30)  # from the old end date, not from today


def test_expired_premium_restarts_from_today(world, session, loyalty_on):
    give_premium(session, world.client_user, days=-10)
    world.client.post("/api/v1/me/premium", json={"card_number": OK_CARD})
    left = premium_card(session, world.client_user).expires_at - datetime.now(UTC)
    assert timedelta(days=29) < left <= timedelta(days=30)


def test_declined_premium_payment(world, session, loyalty_on):
    response = world.client.post("/api/v1/me/premium", json={"card_number": DECLINED})
    assert response.status_code == 409 and response.json()["code"] == "payment_declined"
    assert premium_card(session, world.client_user) is None


def test_premium_off_sale(world, session):
    response = world.client.post("/api/v1/me/premium", json={"card_number": OK_CARD})
    assert response.status_code == 409 and response.json()["code"] == "premium_unavailable"


def test_premium_makes_standard_delivery_free(world, session, loyalty_on):
    world.client.post("/api/v1/me/premium", json={"card_number": OK_CARD})
    body = {
        "restaurant_id": world.restaurant.id,
        "items": [{"dish_id": world.dish.id, "quantity": 1}],
        "address_id": world.address.id,
    }
    standard = world.client.post("/api/v1/orders/quote", json=body | {"delivery_type": "standard"}).json()
    express = world.client.post("/api/v1/orders/quote", json=body | {"delivery_type": "express"}).json()
    amounts = lambda q: {l["kind"]: Decimal(l["amount"]) for l in q["lines"]}  # noqa: E731
    assert amounts(standard)["delivery"] + amounts(standard)["premium"] == 0
    assert amounts(express)["delivery"] + amounts(express)["premium"] > 0
    assert amounts(express)["premium"] == amounts(standard)["premium"]


def test_expired_premium_does_not_apply(world, session, loyalty_on):
    give_premium(session, world.client_user, days=-1)
    quote = world.client.post(
        "/api/v1/orders/quote",
        json={
            "restaurant_id": world.restaurant.id,
            "items": [{"dish_id": world.dish.id, "quantity": 1}],
            "delivery_type": "standard",
            "address_id": world.address.id,
        },
    ).json()
    assert all(line["kind"] != "premium" for line in quote["lines"])
    assert world.client.get("/api/v1/me/loyalty").json()["premium"]["active"] is False


def test_loyalty_page_is_for_clients(world):
    assert world.manager.get("/api/v1/me/loyalty").status_code == 403


def test_migration_turns_programme_on(session):
    defaults = dict(
        session.execute(
            text(
                "SELECT column_name, column_default FROM information_schema.columns "
                "WHERE table_name = 'settings' AND column_name IN ('bonus_percent', 'premium_enabled')"
            )
        ).all()
    )
    assert defaults["premium_enabled"] == "true"
    assert defaults["bonus_percent"] == "'5'::numeric"
