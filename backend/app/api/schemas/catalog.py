from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class CuisineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    name: str


class RestaurantOut(BaseModel):
    id: int
    name: str
    description: str
    image_url: str | None
    cuisine: CuisineOut
    address: str
    lat: float
    lng: float
    prep_minutes: int
    rating: float | None
    reviews_count: int
    avg_price: Decimal | None
    delivery_minutes: int
    is_favorite: bool

    @classmethod
    def from_summary(cls, summary) -> "RestaurantOut":
        r = summary.restaurant
        return cls(
            id=r.id,
            name=r.name,
            description=r.description,
            image_url=r.image_url,
            cuisine=CuisineOut.model_validate(summary.cuisine),
            address=r.address,
            lat=r.lat,
            lng=r.lng,
            prep_minutes=r.prep_minutes,
            rating=summary.rating,
            reviews_count=summary.reviews_count,
            avg_price=summary.avg_price,
            delivery_minutes=summary.delivery_minutes,
            is_favorite=summary.is_favorite,
        )


class DishOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    price: Decimal
    category: str
    image_url: str | None
    is_available: bool


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    rating: int
    text: str
    author: str
    created_at: datetime
