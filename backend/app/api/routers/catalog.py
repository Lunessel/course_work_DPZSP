from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import optional_user
from app.api.schemas.catalog import CuisineOut, DishOut, RestaurantOut, ReviewOut
from app.domain.errors import ValidationError
from app.domain.geo import GeoPoint
from app.infrastructure.db import get_session
from app.infrastructure.models import UserRow
from app.services.catalog import CatalogFilter, CatalogService

router = APIRouter(tags=["catalog"])


@router.get("/cuisines", response_model=list[CuisineOut])
def cuisines(session: Session = Depends(get_session)):
    return CatalogService(session).cuisines()


@router.get("/restaurants", response_model=list[RestaurantOut])
def restaurants(
    cuisine: Annotated[str | None, Query(max_length=50)] = None,
    max_price: Annotated[Decimal | None, Query(gt=0, le=100000)] = None,
    max_time: Annotated[int | None, Query(gt=0, le=600)] = None,
    min_rating: Annotated[float | None, Query(ge=1, le=5)] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    lng: Annotated[float | None, Query(ge=-180, le=180)] = None,
    user: UserRow | None = Depends(optional_user),
    session: Session = Depends(get_session),
):
    if (lat is None) != (lng is None):
        raise ValidationError("Вкажіть обидві координати: lat і lng")
    filters = CatalogFilter(
        cuisine=cuisine,
        max_price=max_price,
        max_time=max_time,
        min_rating=min_rating,
        q=q,
        point=GeoPoint(lat, lng) if lat is not None else None,
    )
    return [RestaurantOut.from_summary(s) for s in CatalogService(session).restaurants(filters, user)]


@router.get("/restaurants/{restaurant_id}", response_model=RestaurantOut)
def restaurant(
    restaurant_id: int,
    user: UserRow | None = Depends(optional_user),
    session: Session = Depends(get_session),
):
    return RestaurantOut.from_summary(CatalogService(session).restaurant(restaurant_id, user))


@router.get("/restaurants/{restaurant_id}/menu", response_model=list[DishOut])
def menu(restaurant_id: int, session: Session = Depends(get_session)):
    return CatalogService(session).menu(restaurant_id)


@router.get("/restaurants/{restaurant_id}/reviews", response_model=list[ReviewOut])
def reviews(restaurant_id: int, session: Session = Depends(get_session)):
    return CatalogService(session).reviews(restaurant_id)
