from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field

from app.domain.enums import DeliveryType
from app.domain.pricing import LineKind
from app.services.checkout import CartItem, Quote, QuoteRequest


class CartItemIn(BaseModel):
    dish_id: int
    quantity: Annotated[int, Field(ge=1, le=50)]


class QuoteIn(BaseModel):
    restaurant_id: int
    items: Annotated[list[CartItemIn], Field(min_length=1, max_length=50)]
    delivery_type: DeliveryType
    address_id: int | None = None
    bonus_points: Annotated[int, Field(ge=0, le=1_000_000)] = 0

    def to_request(self) -> QuoteRequest:
        return QuoteRequest(
            restaurant_id=self.restaurant_id,
            items=[CartItem(i.dish_id, i.quantity) for i in self.items],
            delivery_type=self.delivery_type,
            address_id=self.address_id,
            bonus_points=self.bonus_points,
        )


class QuotedItemOut(BaseModel):
    dish_id: int
    name: str
    unit_price: Decimal
    quantity: int
    line_total: Decimal


class PriceLineOut(BaseModel):
    kind: LineKind
    label: str
    amount: Decimal


class QuoteOut(BaseModel):
    items: list[QuotedItemOut]
    lines: list[PriceLineOut]
    food_total: Decimal
    bonus_spent: int
    total: Decimal
    eta_minutes: int

    @classmethod
    def from_quote(cls, quote: Quote) -> "QuoteOut":
        return cls(
            items=[
                QuotedItemOut(
                    dish_id=i.dish_id,
                    name=i.name,
                    unit_price=i.unit_price,
                    quantity=i.quantity,
                    line_total=i.line_total,
                )
                for i in quote.items
            ],
            lines=[PriceLineOut(kind=l.kind, label=l.label, amount=l.amount) for l in quote.price.lines],
            food_total=quote.price.food_total,
            bonus_spent=quote.price.bonus_spent,
            total=quote.price.total,
            eta_minutes=quote.eta_minutes,
        )
