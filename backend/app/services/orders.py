"""Read side for orders: what each role is allowed to see."""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.domain.enums import OrderStatus
from app.domain.errors import NotFoundError
from app.infrastructure.models import OrderRow, RestaurantRow, UserRow

_LOAD = (
    selectinload(OrderRow.items),
    selectinload(OrderRow.payment),
    selectinload(OrderRow.restaurant),
    selectinload(OrderRow.history),
    selectinload(OrderRow.review),
)

# What a restaurant still has to work on; unpaid online orders are not its business yet.
MANAGER_QUEUE = (OrderStatus.NEW, OrderStatus.ACCEPTED, OrderStatus.PREPARING, OrderStatus.READY)


def restaurant_of(session: Session, manager: UserRow) -> RestaurantRow:
    restaurant = session.scalar(select(RestaurantRow).where(RestaurantRow.manager_id == manager.id))
    if restaurant is None:
        raise NotFoundError("Вам ще не призначено заклад", code="no_restaurant")
    return restaurant


class OrderQueries:
    def __init__(self, session: Session):
        self.session = session

    def for_client(self, user: UserRow, limit: int = 50) -> list[OrderRow]:
        query = (
            select(OrderRow)
            .options(*_LOAD)
            .where(OrderRow.client_id == user.id)
            .order_by(OrderRow.created_at.desc(), OrderRow.id.desc())
            .limit(limit)
        )
        return list(self.session.scalars(query))

    def get_for_client(self, user: UserRow, order_id: int) -> OrderRow:
        """Someone else's order looks exactly like a missing one."""
        return self._one(OrderRow.id == order_id, OrderRow.client_id == user.id)

    def manager_queue(self, manager: UserRow) -> list[OrderRow]:
        """Active orders of the manager's restaurant, oldest first."""
        restaurant = restaurant_of(self.session, manager)
        query = (
            select(OrderRow)
            .options(*_LOAD, selectinload(OrderRow.client))
            .where(OrderRow.restaurant_id == restaurant.id, OrderRow.status.in_(MANAGER_QUEUE))
            .order_by(OrderRow.created_at, OrderRow.id)
        )
        return list(self.session.scalars(query))

    def get_for_manager(self, manager: UserRow, order_id: int) -> OrderRow:
        return self._one(
            OrderRow.id == order_id,
            OrderRow.restaurant_id == restaurant_of(self.session, manager).id,
            OrderRow.status != OrderStatus.AWAITING_PAYMENT,
            extra=(selectinload(OrderRow.client),),
        )

    def _one(self, *where, extra=()) -> OrderRow:
        # populate_existing: a use case may have just changed this row in the same session.
        query = select(OrderRow).options(*_LOAD, *extra).where(*where)
        row = self.session.scalar(query.execution_options(populate_existing=True))
        if row is None:
            raise NotFoundError("Замовлення не знайдено")
        return row
