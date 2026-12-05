from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.api.schemas.admin import (
    AdminCuisineOut,
    AdminOrderOut,
    AdminRestaurantOut,
    AdminUserOut,
    CourierAssignIn,
    CuisineIn,
    RestaurantDeletedOut,
    RestaurantIn,
    SettingsIO,
    UserCreateIn,
    UserPatchIn,
)
from app.domain.enums import OrderStatus, Role
from app.infrastructure.db import get_session
from app.infrastructure.models import UserRow
from app.services.admin import CuisineAdmin, OrderAdmin, RestaurantAdmin, SettingsAdmin, UserAdmin

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_role(Role.ADMIN))])
admin_only = require_role(Role.ADMIN)


# --- cuisines ----------------------------------------------------------------------


@router.get("/cuisines", response_model=list[AdminCuisineOut])
def list_cuisines(session: Session = Depends(get_session)):
    return [AdminCuisineOut.from_row(c) for c in CuisineAdmin(session).list()]


@router.post("/cuisines", response_model=AdminCuisineOut, status_code=status.HTTP_201_CREATED)
def create_cuisine(data: CuisineIn, session: Session = Depends(get_session)):
    return AdminCuisineOut.from_row(CuisineAdmin(session).create(data.to_data()))


@router.put("/cuisines/{cuisine_id}", response_model=AdminCuisineOut)
def update_cuisine(cuisine_id: int, data: CuisineIn, session: Session = Depends(get_session)):
    return AdminCuisineOut.from_row(CuisineAdmin(session).update(cuisine_id, data.to_data()))


@router.delete("/cuisines/{cuisine_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_cuisine(cuisine_id: int, session: Session = Depends(get_session)):
    """409 while any restaurant uses the cuisine."""
    CuisineAdmin(session).delete(cuisine_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- restaurants -------------------------------------------------------------------


@router.get("/restaurants", response_model=list[AdminRestaurantOut])
def list_restaurants(session: Session = Depends(get_session)):
    """All restaurants, the inactive ones too."""
    return [AdminRestaurantOut.from_row(r) for r in RestaurantAdmin(session).list()]


@router.post("/restaurants", response_model=AdminRestaurantOut, status_code=status.HTTP_201_CREATED)
def create_restaurant(data: RestaurantIn, session: Session = Depends(get_session)):
    return AdminRestaurantOut.from_row(RestaurantAdmin(session).create(data.to_data()))


@router.put("/restaurants/{restaurant_id}", response_model=AdminRestaurantOut)
def update_restaurant(restaurant_id: int, data: RestaurantIn, session: Session = Depends(get_session)):
    return AdminRestaurantOut.from_row(RestaurantAdmin(session).update(restaurant_id, data.to_data()))


@router.delete("/restaurants/{restaurant_id}", response_model=RestaurantDeletedOut)
def delete_restaurant(restaurant_id: int, session: Session = Depends(get_session)):
    """Deletes a restaurant, or deactivates it (is_active=false) if it has orders."""
    return RestaurantDeletedOut(deleted=RestaurantAdmin(session).delete(restaurant_id))


# --- users -------------------------------------------------------------------------


@router.get("/users", response_model=list[AdminUserOut])
def list_users(
    role: Role | None = None,
    q: str | None = Query(default=None, max_length=100),
    session: Session = Depends(get_session),
):
    return [AdminUserOut.from_view(v) for v in UserAdmin(session).list(role, q)]


@router.post("/users", response_model=AdminUserOut, status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreateIn, session: Session = Depends(get_session)):
    return AdminUserOut.from_view(UserAdmin(session).create(data.to_data()))


@router.patch("/users/{user_id}", response_model=AdminUserOut)
def update_user(
    user_id: int,
    data: UserPatchIn,
    admin: UserRow = Depends(admin_only),
    session: Session = Depends(get_session),
):
    """Role, activity, name or phone. An admin cannot demote or deactivate themselves."""
    return AdminUserOut.from_view(UserAdmin(session).update(admin, user_id, data.to_change()))


# --- orders ------------------------------------------------------------------------


@router.get("/orders", response_model=list[AdminOrderOut])
def list_orders(status_filter: OrderStatus | None = Query(default=None, alias="status"),
                session: Session = Depends(get_session)):
    """The latest 200 orders, newest first."""
    return [AdminOrderOut.from_row(row) for row in OrderAdmin(session).list(status_filter)]


@router.put("/orders/{order_id}/courier", response_model=AdminOrderOut)
def reassign_courier(order_id: int, data: CourierAssignIn, session: Session = Depends(get_session)):
    """Gives an order that is not on the way yet to another free courier."""
    return AdminOrderOut.from_row(OrderAdmin(session).reassign(order_id, data.courier_id))


# --- settings ----------------------------------------------------------------------


@router.get("/settings", response_model=SettingsIO)
def get_settings(session: Session = Depends(get_session)):
    return SettingsIO.from_row(SettingsAdmin(session).get())


@router.put("/settings", response_model=SettingsIO)
def update_settings(data: SettingsIO, session: Session = Depends(get_session)):
    return SettingsIO.from_row(SettingsAdmin(session).update(data.to_data()))
