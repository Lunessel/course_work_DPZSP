"""Bonus points, discount tiers and the premium card."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.domain.enums import OrderStatus, PaymentMethod, PaymentStatus
from app.domain.errors import ConflictError
from app.domain.orders.entities import Order
from app.domain.payments import payment_creator_for
from app.infrastructure.models import (
    BonusKind,
    BonusTransactionRow,
    LoyaltyAccountRow,
    OrderRow,
    PremiumCardRow,
    UserRow,
)
from app.infrastructure.unit_of_work import unit_of_work
from app.services.settings import load_settings, loyalty_rules_from


@dataclass(frozen=True)
class Tier:
    orders: int
    percent: Decimal


@dataclass(frozen=True)
class Premium:
    enabled: bool
    active: bool
    expires_at: datetime | None
    price: Decimal
    days: int


@dataclass(frozen=True)
class LoyaltySummary:
    balance: int
    completed_orders: int
    discount_percent: Decimal
    next_tier: Tier | None
    tiers: list[Tier]
    bonus_percent: Decimal
    bonus_max_share: Decimal
    transactions: list[BonusTransactionRow]
    premium: Premium


class LoyaltyService:
    def __init__(self, session: Session):
        self.session = session

    # --- reactions to order events (inside the use case's transaction) -----------

    def earn(self, order: Order) -> int:
        """Bonus for a completed order: a percent of the food after discount and points."""
        points = loyalty_rules_from(load_settings(self.session)).earned(order.price.food_total)
        if points <= 0 or self._recorded(order.id, BonusKind.EARN):
            return 0
        self._change_balance(order.client_id, points, order.id, BonusKind.EARN)
        return points

    def refund(self, order: Order) -> int:
        """Points spent on a cancelled order go back to the client."""
        points = order.price.bonus_spent
        if points <= 0 or self._recorded(order.id, BonusKind.REFUND):
            return 0
        self._change_balance(order.client_id, points, order.id, BonusKind.REFUND)
        return points

    # --- client use cases ----------------------------------------------------------

    def summary(self, user: UserRow) -> LoyaltySummary:
        settings = load_settings(self.session)
        rules = loyalty_rules_from(settings)
        completed = self.session.scalar(
            select(func.count()).select_from(OrderRow).where(
                OrderRow.client_id == user.id, OrderRow.status == OrderStatus.COMPLETED
            )
        )
        tiers = [Tier(n, p) for n, p in rules.tiers]
        transactions = self.session.scalars(
            select(BonusTransactionRow)
            .where(BonusTransactionRow.user_id == user.id)
            .order_by(BonusTransactionRow.id.desc())
            .limit(30)
        )
        return LoyaltySummary(
            balance=self._account(user.id).balance,
            completed_orders=completed,
            discount_percent=rules.discount_for(completed),
            next_tier=next((t for t in tiers if t.orders > completed), None),
            tiers=tiers,
            bonus_percent=rules.bonus_percent,
            bonus_max_share=rules.bonus_max_share,
            transactions=list(transactions),
            premium=self._premium(user.id),
        )

    def buy_premium(self, user: UserRow, card_number: str) -> Premium:
        """Simulated card payment; buying again extends the card from its current end date."""
        with unit_of_work(self.session):
            # The account row serialises two parallel purchases by the same client.
            self._account(user.id, for_update=True)
            settings = load_settings(self.session)
            if not settings.premium_enabled:
                raise ConflictError("Преміум-картка зараз недоступна", code="premium_unavailable")
            result = payment_creator_for(PaymentMethod.ONLINE).pay(settings.premium_price, card_number)
            if result.status is not PaymentStatus.PAID:
                raise ConflictError("Оплату відхилено банком. Спробуйте іншу картку.", code="payment_declined")

            now = datetime.now(UTC)
            card = self.session.scalar(select(PremiumCardRow).where(PremiumCardRow.user_id == user.id))
            if card is None:
                card = PremiumCardRow(user_id=user.id, expires_at=now)
                self.session.add(card)
            card.expires_at = max(card.expires_at, now) + timedelta(days=settings.premium_days)
            self.session.flush()
        return self._premium(user.id)

    # --- internals -----------------------------------------------------------------

    def _premium(self, user_id: int) -> Premium:
        settings = load_settings(self.session)
        expires_at = self.session.scalar(select(PremiumCardRow.expires_at).where(PremiumCardRow.user_id == user_id))
        active = expires_at is not None and expires_at > datetime.now(UTC)
        return Premium(settings.premium_enabled, active, expires_at, settings.premium_price, settings.premium_days)

    def _recorded(self, order_id: int, kind: BonusKind) -> bool:
        return self.session.scalar(
            select(exists().where(BonusTransactionRow.order_id == order_id, BonusTransactionRow.kind == kind))
        )

    def _change_balance(self, user_id: int, points: int, order_id: int, kind: BonusKind) -> None:
        account = self._account(user_id, for_update=True)
        account.balance += points
        self.session.add(BonusTransactionRow(user_id=user_id, order_id=order_id, amount=points, kind=kind))
        self.session.flush()

    def _account(self, user_id: int, for_update: bool = False) -> LoyaltyAccountRow:
        query = select(LoyaltyAccountRow).where(LoyaltyAccountRow.user_id == user_id)
        if for_update:
            query = query.with_for_update().execution_options(populate_existing=True)
        account = self.session.scalar(query)
        if account is None:
            account = LoyaltyAccountRow(user_id=user_id, balance=0)
            self.session.add(account)
            self.session.flush()
        return account
