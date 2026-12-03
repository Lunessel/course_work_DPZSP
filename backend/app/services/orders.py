"""Read side for orders: what each role is allowed to see."""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.domain.errors import NotFoundError
from app.infrastructure.models import OrderRow, UserRow

_LOAD = (selectinload(OrderRow.items), selectinload(OrderRow.payment), selectinload(OrderRow.restaurant))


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
        row = self.session.scalar(
            select(OrderRow).options(*_LOAD).where(OrderRow.id == order_id, OrderRow.client_id == user.id)
        )
        if row is None:
            raise NotFoundError("Замовлення не знайдено")
        return row
