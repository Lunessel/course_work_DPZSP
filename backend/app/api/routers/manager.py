from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import AfterValidator, BaseModel, Field, StringConstraints
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.api.schemas.catalog import DishOut
from app.api.schemas.orders import OrderOut
from app.domain.enums import Role
from app.domain.money import money
from app.domain.orders.states import OrderAction
from app.infrastructure.db import get_session
from app.infrastructure.models import OrderRow, UserRow
from app.services.menu import DishData, MenuService
from app.services.orders import OrderQueries, restaurant_of
from app.services.workflow import OrderWorkflowService

router = APIRouter(prefix="/manager", tags=["manager"])
manager_only = require_role(Role.MANAGER)


class ManagedRestaurantOut(BaseModel):
    id: int
    name: str
    address: str
    prep_minutes: int


class ManagerOrderOut(OrderOut):
    client_name: str
    client_phone: str

    @classmethod
    def from_row(cls, row: OrderRow) -> "ManagerOrderOut":
        base = OrderOut.from_row(row).model_dump()
        return cls(**base, client_name=row.client.full_name, client_phone=row.client.phone)


Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]


class DishIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    description: Text = ""
    price: Annotated[Decimal, Field(gt=0, le=100_000, decimal_places=2), AfterValidator(money)]
    category: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
    image_url: Annotated[str, StringConstraints(max_length=500, pattern=r"^https?://\S+$")] | None = None
    is_available: bool = True

    def to_data(self) -> DishData:
        return DishData(**self.model_dump())


class DishDeletedOut(BaseModel):
    deleted: bool  # False: the dish is in past orders, so it was only hidden


@router.get("/restaurant", response_model=ManagedRestaurantOut)
def my_restaurant(user: UserRow = Depends(manager_only), session: Session = Depends(get_session)):
    r = restaurant_of(session, user)
    return ManagedRestaurantOut(id=r.id, name=r.name, address=r.address, prep_minutes=r.prep_minutes)


@router.get("/orders", response_model=list[ManagerOrderOut])
def queue(user: UserRow = Depends(manager_only), session: Session = Depends(get_session)):
    """Orders the restaurant still works on: new, accepted, preparing, ready."""
    return [ManagerOrderOut.from_row(row) for row in OrderQueries(session).manager_queue(user)]


def _action_route(path: str, action: OrderAction, summary: str) -> None:
    def endpoint(
        order_id: int, user: UserRow = Depends(manager_only), session: Session = Depends(get_session)
    ):
        OrderWorkflowService(session).perform(user, order_id, action)
        return ManagerOrderOut.from_row(OrderQueries(session).get_for_manager(user, order_id))

    router.add_api_route(
        f"/orders/{{order_id}}/{path}",
        endpoint,
        methods=["POST"],
        response_model=ManagerOrderOut,
        summary=summary,
        name=f"manager_{action.value}",
    )


_action_route("accept", OrderAction.ACCEPT, "Accept a new order")
_action_route("reject", OrderAction.REJECT, "Reject a new order")
_action_route("prepare", OrderAction.PREPARE, "Start cooking")
_action_route("ready", OrderAction.MARK_READY, "Mark as ready")
_action_route("hand-over", OrderAction.HAND_OVER, "Hand a pickup order to the client")


@router.get("/dishes", response_model=list[DishOut])
def list_dishes(user: UserRow = Depends(manager_only), session: Session = Depends(get_session)):
    return MenuService(session).list(user)


@router.post("/dishes", response_model=DishOut, status_code=status.HTTP_201_CREATED)
def create_dish(data: DishIn, user: UserRow = Depends(manager_only), session: Session = Depends(get_session)):
    return MenuService(session).create(user, data.to_data())


@router.put("/dishes/{dish_id}", response_model=DishOut)
def update_dish(
    dish_id: int, data: DishIn, user: UserRow = Depends(manager_only), session: Session = Depends(get_session)
):
    return MenuService(session).update(user, dish_id, data.to_data())


@router.delete("/dishes/{dish_id}", response_model=DishDeletedOut)
def delete_dish(dish_id: int, user: UserRow = Depends(manager_only), session: Session = Depends(get_session)):
    """Deletes a dish, or hides it (is_available=false) if it appears in orders."""
    return DishDeletedOut(deleted=MenuService(session).delete(user, dish_id))
