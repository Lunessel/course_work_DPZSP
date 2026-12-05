from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field

from app.domain.enums import DeliveryType, OrderStatus, PaymentMethod, PaymentStatus
from app.domain.pricing import LineKind
from app.infrastructure.models import OrderRow
from app.services.checkout import CartItem, PlaceOrderRequest, Quote, QuoteRequest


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


class PlaceOrderIn(QuoteIn):
    payment_method: PaymentMethod

    def to_place_request(self) -> PlaceOrderRequest:
        return PlaceOrderRequest(
            restaurant_id=self.restaurant_id,
            items=[CartItem(i.dish_id, i.quantity) for i in self.items],
            delivery_type=self.delivery_type,
            payment_method=self.payment_method,
            address_id=self.address_id,
            bonus_points=self.bonus_points,
        )


class OrderItemOut(BaseModel):
    dish_id: int
    name: str
    unit_price: Decimal
    quantity: int


class RestaurantRefOut(BaseModel):
    id: int
    name: str


class PaymentOut(BaseModel):
    method: PaymentMethod
    status: PaymentStatus


class StatusChangeOut(BaseModel):
    status: OrderStatus
    created_at: datetime


class ReviewRefOut(BaseModel):
    rating: int
    text: str


class OrderOut(BaseModel):
    id: int
    status: OrderStatus
    restaurant: RestaurantRefOut
    items: list[OrderItemOut]
    lines: list[PriceLineOut]
    food_total: Decimal
    bonus_spent: int
    total: Decimal
    delivery_type: DeliveryType
    address_text: str | None
    eta_minutes: int
    payment: PaymentOut
    history: list[StatusChangeOut]
    review: ReviewRefOut | None
    created_at: datetime

    @classmethod
    def from_row(cls, row: OrderRow) -> "OrderOut":
        return cls(
            id=row.id,
            status=row.status,
            restaurant=RestaurantRefOut(id=row.restaurant.id, name=row.restaurant.name),
            items=[
                OrderItemOut(dish_id=i.dish_id, name=i.name, unit_price=i.unit_price, quantity=i.quantity)
                for i in row.items
            ],
            lines=[PriceLineOut(**line) for line in row.price_lines],
            food_total=row.food_total,
            bonus_spent=row.bonus_spent,
            total=row.total,
            delivery_type=row.delivery_type,
            address_text=row.address_text,
            eta_minutes=row.eta_minutes,
            payment=PaymentOut(method=row.payment.method, status=row.payment.status),
            history=[StatusChangeOut(status=h.status, created_at=h.created_at) for h in row.history],
            review=None if row.review is None else ReviewRefOut(rating=row.review.rating, text=row.review.text),
            created_at=row.created_at,
        )
