"""Menu management for a restaurant manager: only dishes of their own restaurant."""

from dataclasses import asdict, dataclass
from decimal import Decimal

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.domain.errors import NotFoundError
from app.infrastructure.models import DishRow, OrderItemRow, UserRow
from app.infrastructure.unit_of_work import unit_of_work
from app.services.orders import restaurant_of


@dataclass(frozen=True)
class DishData:
    name: str
    description: str
    price: Decimal
    category: str
    image_url: str | None
    is_available: bool


class MenuService:
    def __init__(self, session: Session):
        self.session = session

    def list(self, manager: UserRow) -> list[DishRow]:
        restaurant = restaurant_of(self.session, manager)
        query = select(DishRow).where(DishRow.restaurant_id == restaurant.id).order_by(DishRow.id)
        return list(self.session.scalars(query))

    def create(self, manager: UserRow, data: DishData) -> DishRow:
        dish = DishRow(restaurant_id=restaurant_of(self.session, manager).id, **asdict(data))
        with unit_of_work(self.session):
            self.session.add(dish)
        return dish

    def update(self, manager: UserRow, dish_id: int, data: DishData) -> DishRow:
        dish = self._own_dish(manager, dish_id)
        with unit_of_work(self.session):
            for key, value in asdict(data).items():
                setattr(dish, key, value)
        return dish

    def delete(self, manager: UserRow, dish_id: int) -> bool:
        """Deletes a dish; one that appears in orders is only hidden. Returns True if deleted."""
        dish = self._own_dish(manager, dish_id)
        ordered = self.session.scalar(select(exists().where(OrderItemRow.dish_id == dish.id)))
        with unit_of_work(self.session):
            if ordered:
                dish.is_available = False
            else:
                self.session.delete(dish)
        return not ordered

    def _own_dish(self, manager: UserRow, dish_id: int) -> DishRow:
        dish = self.session.get(DishRow, dish_id)
        if dish is None or dish.restaurant_id != restaurant_of(self.session, manager).id:
            raise NotFoundError("Страву не знайдено")
        return dish
