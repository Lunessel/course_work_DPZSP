from sqlalchemy import exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.enums import OrderStatus
from app.domain.errors import ConflictError, NotFoundError
from app.infrastructure.models import FavoriteRow, OrderRow, RestaurantRow, ReviewRow, UserRow
from app.infrastructure.unit_of_work import unit_of_work


class ReviewService:
    def __init__(self, session: Session):
        self.session = session

    def create(self, user: UserRow, order_id: int, rating: int, text: str) -> ReviewRow:
        """One review per completed order of the client; the restaurant rating is recomputed on read."""
        order = self.session.get(OrderRow, order_id)
        if order is None or order.client_id != user.id:
            raise NotFoundError("Замовлення не знайдено")
        if order.status is not OrderStatus.COMPLETED:
            raise ConflictError("Відгук можна залишити лише після отримання замовлення", code="not_completed")
        review = ReviewRow(
            order_id=order.id, client_id=user.id, restaurant_id=order.restaurant_id, rating=rating, text=text
        )
        try:
            with unit_of_work(self.session):
                if self.session.scalar(select(exists().where(ReviewRow.order_id == order.id))):
                    raise ConflictError("Ви вже залишили відгук на це замовлення", code="already_reviewed")
                self.session.add(review)
        except IntegrityError as error:  # a parallel request was a moment faster
            raise ConflictError("Ви вже залишили відгук на це замовлення", code="already_reviewed") from error
        return review


class FavoriteService:
    def __init__(self, session: Session):
        self.session = session

    def add(self, user: UserRow, restaurant_id: int) -> None:
        """Idempotent: adding a favourite twice is not an error."""
        if self.session.get(RestaurantRow, restaurant_id) is None:
            raise NotFoundError("Заклад не знайдено")
        try:
            with unit_of_work(self.session):
                if self.session.get(FavoriteRow, (user.id, restaurant_id)) is None:
                    self.session.add(FavoriteRow(user_id=user.id, restaurant_id=restaurant_id))
        except IntegrityError:
            pass  # added by a parallel request: the result is the same

    def remove(self, user: UserRow, restaurant_id: int) -> None:
        with unit_of_work(self.session):
            favorite = self.session.get(FavoriteRow, (user.id, restaurant_id))
            if favorite is not None:
                self.session.delete(favorite)
