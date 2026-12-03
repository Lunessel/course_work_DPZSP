from typing import Annotated

from fastapi import APIRouter, Depends, Header, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.api.schemas.orders import OrderOut, PlaceOrderIn, QuoteIn, QuoteOut
from app.domain.enums import Role
from app.domain.orders.states import OrderAction
from app.infrastructure.db import get_session
from app.infrastructure.models import UserRow
from app.services.checkout import CheckoutService
from app.services.orders import OrderQueries
from app.services.payments import PaymentService
from app.services.workflow import OrderWorkflowService

router = APIRouter(prefix="/orders", tags=["orders"])
client_only = require_role(Role.CLIENT)
IdempotencyKey = Annotated[str | None, Header(alias="Idempotency-Key", max_length=64)]


@router.post("/quote", response_model=QuoteOut)
def quote(data: QuoteIn, user: UserRow = Depends(client_only), session: Session = Depends(get_session)):
    """Prices a cart without creating an order."""
    return QuoteOut.from_quote(CheckoutService(session).quote(user, data.to_request()))


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def place_order(
    data: PlaceOrderIn,
    idempotency_key: IdempotencyKey = None,
    user: UserRow = Depends(client_only),
    session: Session = Depends(get_session),
):
    """Creates an order. Send the same Idempotency-Key when retrying to avoid duplicates."""
    order = CheckoutService(session).place(user, data.to_place_request(), idempotency_key)
    return OrderOut.from_row(OrderQueries(session).get_for_client(user, order.id))


@router.get("", response_model=list[OrderOut])
def my_orders(user: UserRow = Depends(client_only), session: Session = Depends(get_session)):
    return [OrderOut.from_row(row) for row in OrderQueries(session).for_client(user)]


@router.get("/{order_id}", response_model=OrderOut)
def get_order(order_id: int, user: UserRow = Depends(client_only), session: Session = Depends(get_session)):
    return OrderOut.from_row(OrderQueries(session).get_for_client(user, order_id))


class PayIn(BaseModel):
    card_number: str = Field(max_length=32)


@router.post("/{order_id}/pay", response_model=OrderOut)
def pay(
    order_id: int,
    data: PayIn,
    user: UserRow = Depends(client_only),
    session: Session = Depends(get_session),
):
    """Simulated online payment. Test card 4000 0000 0000 0002 is always declined."""
    PaymentService(session).pay(user, order_id, data.card_number)
    return OrderOut.from_row(OrderQueries(session).get_for_client(user, order_id))


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel(order_id: int, user: UserRow = Depends(client_only), session: Session = Depends(get_session)):
    """Possible until the restaurant starts cooking. Money that was taken is refunded."""
    OrderWorkflowService(session).perform(user, order_id, OrderAction.CANCEL)
    return OrderOut.from_row(OrderQueries(session).get_for_client(user, order_id))
