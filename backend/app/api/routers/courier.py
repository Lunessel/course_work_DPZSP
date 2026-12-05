from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import require_role
from app.api.schemas.orders import OrderItemOut, PaymentOut
from app.domain.enums import DeliveryType, OrderStatus, Role
from app.domain.geo import GeoPoint
from app.domain.orders.states import OrderAction
from app.infrastructure.db import get_session
from app.infrastructure.models import CourierProfileRow, OrderRow, UserRow
from app.services.dispatch import DispatchService
from app.services.workflow import OrderWorkflowService

router = APIRouter(prefix="/courier", tags=["courier"])
courier_only = require_role(Role.COURIER)


class PlaceOut(BaseModel):
    name: str
    address: str
    lat: float
    lng: float


class CourierOrderOut(BaseModel):
    id: int
    status: OrderStatus
    delivery_type: DeliveryType
    restaurant: PlaceOut
    client: PlaceOut  # name and delivery address of the client
    client_phone: str
    items: list[OrderItemOut]
    total: Decimal
    payment: PaymentOut


class CourierStateOut(BaseModel):
    on_shift: bool
    lat: float | None
    lng: float | None
    deliveries_in_shift: int
    order: CourierOrderOut | None


class ShiftIn(BaseModel):
    on_shift: bool
    lat: Annotated[float, Field(ge=-90, le=90)] | None = None
    lng: Annotated[float, Field(ge=-180, le=180)] | None = None

    def point(self) -> GeoPoint | None:
        return None if self.lat is None or self.lng is None else GeoPoint(self.lat, self.lng)


def _state(session: Session, user: UserRow) -> CourierStateOut:
    dispatch = DispatchService(session)
    profile = session.scalar(
        select(CourierProfileRow)
        .where(CourierProfileRow.user_id == user.id)
        .execution_options(populate_existing=True)
    )
    order = None
    order_id = dispatch.active_order_id(user.id)
    if order_id is not None:
        row = session.scalar(
            select(OrderRow)
            .options(
                selectinload(OrderRow.items),
                selectinload(OrderRow.restaurant),
                selectinload(OrderRow.client),
                selectinload(OrderRow.payment),
            )
            .where(OrderRow.id == order_id)
        )
        r = row.restaurant
        order = CourierOrderOut(
            id=row.id,
            status=row.status,
            delivery_type=row.delivery_type,
            restaurant=PlaceOut(name=r.name, address=r.address, lat=r.lat, lng=r.lng),
            client=PlaceOut(
                name=row.client.full_name, address=row.address_text, lat=row.address_lat, lng=row.address_lng
            ),
            client_phone=row.client.phone,
            items=[
                OrderItemOut(dish_id=i.dish_id, name=i.name, unit_price=i.unit_price, quantity=i.quantity)
                for i in row.items
            ],
            total=row.total,
            payment=PaymentOut(method=row.payment.method, status=row.payment.status),
        )
    return CourierStateOut(
        on_shift=bool(profile and profile.on_shift),
        lat=profile.lat if profile else None,
        lng=profile.lng if profile else None,
        deliveries_in_shift=dispatch.deliveries_in_shift(profile) if profile else 0,
        order=order,
    )


@router.get("/current", response_model=CourierStateOut)
def current(user: UserRow = Depends(courier_only), session: Session = Depends(get_session)):
    """Shift status and the order the courier is carrying now, if any."""
    return _state(session, user)


@router.put("/shift", response_model=CourierStateOut)
def set_shift(data: ShiftIn, user: UserRow = Depends(courier_only), session: Session = Depends(get_session)):
    """Starting a shift needs the courier's position; a waiting order may be assigned at once."""
    DispatchService(session).set_shift(user, data.on_shift, data.point())
    return _state(session, user)


@router.post("/orders/{order_id}/pick-up", response_model=CourierStateOut)
def pick_up(order_id: int, user: UserRow = Depends(courier_only), session: Session = Depends(get_session)):
    OrderWorkflowService(session).perform(user, order_id, OrderAction.PICK_UP)
    return _state(session, user)


@router.post("/orders/{order_id}/deliver", response_model=CourierStateOut)
def deliver(order_id: int, user: UserRow = Depends(courier_only), session: Session = Depends(get_session)):
    """Completes the delivery; the next waiting order, if any, is assigned right away."""
    OrderWorkflowService(session).perform(user, order_id, OrderAction.DELIVER)
    return _state(session, user)
