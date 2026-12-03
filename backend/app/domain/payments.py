"""Payments (GoF Factory Method).

`PaymentCreator` holds the steps every payment goes through (pay, settle, refund)
and leaves one step to subclasses: `create_processor()`, the factory method that
decides which processor does the work. Checkout talks only to the creator, so a
new payment method (say, Apple Pay) is a new creator/processor pair and the
checkout code does not change.

Online payment is simulated: no real gateway is called and card numbers are
neither stored nor logged.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from uuid import uuid4

from app.domain.enums import PaymentMethod, PaymentStatus
from app.domain.errors import ValidationError


@dataclass(frozen=True)
class PaymentResult:
    status: PaymentStatus
    reference: str | None = None


class PaymentProcessor(ABC):
    @abstractmethod
    def charge(self, amount: Decimal, card: str | None) -> PaymentResult: ...

    @abstractmethod
    def settle(self, status: PaymentStatus) -> PaymentStatus:
        """Called when the order is completed."""

    def refund(self, status: PaymentStatus) -> PaymentStatus:
        """Called when the order is cancelled: money is returned only if it was taken."""
        return PaymentStatus.REFUNDED if status is PaymentStatus.PAID else PaymentStatus.CANCELLED


class OnlinePaymentProcessor(PaymentProcessor):
    DECLINED_TEST_CARD = "4000000000000002"

    def charge(self, amount: Decimal, card: str | None) -> PaymentResult:
        digits = (card or "").replace(" ", "")
        if not (len(digits) == 16 and digits.isascii() and digits.isdigit()):
            raise ValidationError("Некоректний номер картки", code="invalid_card")
        if digits == self.DECLINED_TEST_CARD:
            return PaymentResult(PaymentStatus.FAILED)
        return PaymentResult(PaymentStatus.PAID, f"SIM-{uuid4().hex[:12]}")

    def settle(self, status: PaymentStatus) -> PaymentStatus:
        return status  # already paid before the order was accepted


class CashPaymentProcessor(PaymentProcessor):
    def charge(self, amount: Decimal, card: str | None) -> PaymentResult:
        return PaymentResult(PaymentStatus.PENDING)  # paid to the courier or at pickup

    def settle(self, status: PaymentStatus) -> PaymentStatus:
        return PaymentStatus.PAID


class PaymentCreator(ABC):
    @abstractmethod
    def create_processor(self) -> PaymentProcessor:
        """The factory method."""

    def pay(self, amount: Decimal, card: str | None = None) -> PaymentResult:
        return self.create_processor().charge(amount, card)

    def settle(self, status: PaymentStatus) -> PaymentStatus:
        return self.create_processor().settle(status)

    def refund(self, status: PaymentStatus) -> PaymentStatus:
        return self.create_processor().refund(status)


class OnlinePaymentCreator(PaymentCreator):
    def create_processor(self) -> PaymentProcessor:
        return OnlinePaymentProcessor()


class CashPaymentCreator(PaymentCreator):
    def create_processor(self) -> PaymentProcessor:
        return CashPaymentProcessor()


_CREATORS: dict[PaymentMethod, type[PaymentCreator]] = {
    PaymentMethod.ONLINE: OnlinePaymentCreator,
    PaymentMethod.CASH: CashPaymentCreator,
}


def payment_creator_for(method: PaymentMethod) -> PaymentCreator:
    return _CREATORS[method]()
