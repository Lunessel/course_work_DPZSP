from typing import Annotated

from fastapi import APIRouter, Depends, Header, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.orm import Session

from app.api.deps import current_user, require_role
from app.api.schemas.orders import OrderOut, PlaceOrderIn, QuoteIn, QuoteOut
from app.domain.enums import Role
from app.domain.orders.states import OrderAction
from app.infrastructure.db import get_session
from app.infrastructure.models import UserRow
from app.services.checkout import CheckoutService
from app.services.orders import OrderQueries
from app.services.payments import PaymentService
from app.services.reviews import ReviewService
from app.services.tracking import TrackingService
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


class PointOut(BaseModel):
    lat: float
    lng: float


class TrackingOut(BaseModel):
    status: str
    restaurant: PointOut
    destination: PointOut | None
    route: list[PointOut] | None
    approximate: bool  # True: a straight line because the routing service was unavailable
    position: PointOut | None
    progress: float | None
    eta_seconds: int | None


def _point(p) -> PointOut | None:
    return None if p is None else PointOut(lat=p.lat, lng=p.lng)


@router.get("/{order_id}/tracking", response_model=TrackingOut)
def tracking(order_id: int, user: UserRow = Depends(current_user), session: Session = Depends(get_session)):
    """Courier position on the route. For the client, the courier of the order and admins; poll every few seconds."""
    t = TrackingService(session).track(user, order_id)
    return TrackingOut(
        status=t.status.value,
        restaurant=_point(t.restaurant),
        destination=_point(t.destination),
        route=None if t.route is None else [_point(p) for p in t.route],
        approximate=t.approximate,
        position=_point(t.position),
        progress=t.progress,
        eta_seconds=t.eta_seconds,
    )


@router.post("/{order_id}/repeat", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def repeat(
    order_id: int,
    idempotency_key: IdempotencyKey = None,
    user: UserRow = Depends(client_only),
    session: Session = Depends(get_session),
):
    """Places the same order again at current prices. Unavailable dishes -> 409 with their list."""
    order = CheckoutService(session).repeat(user, order_id, idempotency_key)
    return OrderOut.from_row(OrderQueries(session).get_for_client(user, order.id))


class ReviewIn(BaseModel):
    rating: Annotated[int, Field(ge=1, le=5)]
    text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""


@router.post("/{order_id}/review", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def review(
    order_id: int, data: ReviewIn, user: UserRow = Depends(client_only), session: Session = Depends(get_session)
):
    """One review per completed order."""
    ReviewService(session).create(user, order_id, data.rating, data.text)
    return OrderOut.from_row(OrderQueries(session).get_for_client(user, order_id))
