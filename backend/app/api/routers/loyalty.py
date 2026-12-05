from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.domain.enums import Role
from app.infrastructure.db import get_session
from app.infrastructure.models import BonusKind, UserRow
from app.services.loyalty import LoyaltyService, Premium

router = APIRouter(prefix="/me", tags=["loyalty"])
client_only = require_role(Role.CLIENT)


class TierOut(BaseModel):
    orders: int
    percent: Decimal


class TransactionOut(BaseModel):
    order_id: int | None
    amount: int
    kind: BonusKind
    created_at: datetime


class PremiumOut(BaseModel):
    enabled: bool
    active: bool
    expires_at: datetime | None
    price: Decimal
    days: int

    @classmethod
    def of(cls, p: Premium) -> "PremiumOut":
        return cls(enabled=p.enabled, active=p.active, expires_at=p.expires_at, price=p.price, days=p.days)


class LoyaltyOut(BaseModel):
    balance: int
    completed_orders: int
    discount_percent: Decimal
    next_tier: TierOut | None
    tiers: list[TierOut]
    bonus_percent: Decimal
    bonus_max_share: Decimal
    transactions: list[TransactionOut]
    premium: PremiumOut


class PremiumIn(BaseModel):
    card_number: str = Field(max_length=32)


@router.get("/loyalty", response_model=LoyaltyOut)
def loyalty(user: UserRow = Depends(client_only), session: Session = Depends(get_session)):
    """Bonus balance and history, discount level and premium card."""
    s = LoyaltyService(session).summary(user)
    return LoyaltyOut(
        balance=s.balance,
        completed_orders=s.completed_orders,
        discount_percent=s.discount_percent,
        next_tier=None if s.next_tier is None else TierOut(orders=s.next_tier.orders, percent=s.next_tier.percent),
        tiers=[TierOut(orders=t.orders, percent=t.percent) for t in s.tiers],
        bonus_percent=s.bonus_percent,
        bonus_max_share=s.bonus_max_share,
        transactions=[
            TransactionOut(order_id=t.order_id, amount=t.amount, kind=t.kind, created_at=t.created_at)
            for t in s.transactions
        ],
        premium=PremiumOut.of(s.premium),
    )


@router.post("/premium", response_model=PremiumOut)
def buy_premium(data: PremiumIn, user: UserRow = Depends(client_only), session: Session = Depends(get_session)):
    """Simulated payment, test card 4000 0000 0000 0002 is declined. Extends an active card."""
    return PremiumOut.of(LoyaltyService(session).buy_premium(user, data.card_number))
