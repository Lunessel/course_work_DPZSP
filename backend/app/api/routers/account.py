from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.domain.enums import Role
from app.infrastructure.db import get_session
from app.infrastructure.models import UserRow
from app.api.schemas.catalog import RestaurantOut
from app.services.account import AddressService, NewAddress
from app.services.catalog import CatalogFilter, CatalogService
from app.services.reviews import FavoriteService

router = APIRouter(prefix="/me", tags=["account"])
client_only = require_role(Role.CLIENT)


class AddressIn(BaseModel):
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=255)]
    lat: Annotated[float, Field(ge=-90, le=90)]
    lng: Annotated[float, Field(ge=-180, le=180)]


class AddressOut(AddressIn):
    model_config = ConfigDict(from_attributes=True)

    id: int


@router.get("/addresses", response_model=list[AddressOut])
def list_addresses(user: UserRow = Depends(client_only), session: Session = Depends(get_session)):
    return AddressService(session).list(user)


@router.post("/addresses", response_model=AddressOut, status_code=status.HTTP_201_CREATED)
def create_address(
    data: AddressIn, user: UserRow = Depends(client_only), session: Session = Depends(get_session)
):
    return AddressService(session).create(user, NewAddress(**data.model_dump()))


@router.delete("/addresses/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_address(
    address_id: int, user: UserRow = Depends(client_only), session: Session = Depends(get_session)
) -> None:
    AddressService(session).delete(user, address_id)


@router.get("/favorites", response_model=list[RestaurantOut])
def list_favorites(user: UserRow = Depends(client_only), session: Session = Depends(get_session)):
    summaries = CatalogService(session).restaurants(CatalogFilter(favorites_only=True), user)
    return [RestaurantOut.from_summary(s) for s in summaries]


@router.put("/favorites/{restaurant_id}", status_code=status.HTTP_204_NO_CONTENT)
def add_favorite(
    restaurant_id: int, user: UserRow = Depends(client_only), session: Session = Depends(get_session)
) -> None:
    FavoriteService(session).add(user, restaurant_id)


@router.delete("/favorites/{restaurant_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_favorite(
    restaurant_id: int, user: UserRow = Depends(client_only), session: Session = Depends(get_session)
) -> None:
    FavoriteService(session).remove(user, restaurant_id)
