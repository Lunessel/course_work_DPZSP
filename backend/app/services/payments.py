from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import OrderStatus, PaymentMethod, PaymentStatus
from app.domain.errors import ConflictError, NotFoundError
from app.domain.orders.entities import Order
from app.domain.orders.states import OrderAction
from app.domain.payments import payment_creator_for
from app.infrastructure.models import PaymentRow, UserRow
from app.infrastructure.repositories import OrderRepository
from app.infrastructure.unit_of_work import unit_of_work
from app.services.dispatch import dispatch_lock
from app.services.observers import build_publisher


class PaymentService:
    def __init__(self, session: Session):
        self.session = session
        self.orders = OrderRepository(session)

    def pay(self, user: UserRow, order_id: int, card_number: str) -> Order:
        """Pays an online order. A declined card is recorded and the client may try again."""
        declined = False
        with unit_of_work(self.session):
            dispatch_lock(self.session)  # same lock order as every other status change
            # The row lock makes a second parallel payment wait and then see the new status.
            order = self.orders.get(order_id, for_update=True)
            if order.client_id != user.id:
                raise NotFoundError("Замовлення не знайдено")
            awaiting = order.status is OrderStatus.AWAITING_PAYMENT
            if order.payment_method is not PaymentMethod.ONLINE or not awaiting:
                raise ConflictError("Замовлення не потребує оплати", code="not_payable")

            payment = self.session.scalar(select(PaymentRow).where(PaymentRow.order_id == order.id))
            result = payment_creator_for(order.payment_method).pay(order.total, card_number)
            payment.status = result.status
            payment.reference = result.reference
            if result.status is PaymentStatus.PAID:
                order.perform(OrderAction.CONFIRM_PAYMENT)
                self.orders.save(order)
                build_publisher(self.session, user.id).publish_all(order.pull_events())
            else:
                declined = True  # commit the failed attempt, then report it
        if declined:
            raise ConflictError("Оплату відхилено банком. Спробуйте іншу картку.", code="payment_declined")
        return order
