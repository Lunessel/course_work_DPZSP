from decimal import Decimal as D

import pytest

from app.domain.enums import PaymentMethod as M
from app.domain.enums import PaymentStatus as S
from app.domain.errors import ValidationError
from app.domain.payments import (
    CashPaymentCreator,
    CashPaymentProcessor,
    OnlinePaymentCreator,
    OnlinePaymentProcessor,
    payment_creator_for,
)

OK, DECLINED = "4242 4242 4242 4242", "4000 0000 0000 0002"


def test_factory_picks_creator_by_method():
    assert isinstance(payment_creator_for(M.ONLINE), OnlinePaymentCreator)
    assert isinstance(payment_creator_for(M.CASH), CashPaymentCreator)


def test_each_creator_makes_its_own_processor():
    assert isinstance(OnlinePaymentCreator().create_processor(), OnlinePaymentProcessor)
    assert isinstance(CashPaymentCreator().create_processor(), CashPaymentProcessor)


def test_online_paid_with_reference():
    result = payment_creator_for(M.ONLINE).pay(D(10), OK)
    assert result.status is S.PAID and result.reference.startswith("SIM-")


def test_reference_does_not_contain_the_card():
    result = payment_creator_for(M.ONLINE).pay(D(10), OK)
    assert "4242" not in result.reference


def test_online_declined():
    result = payment_creator_for(M.ONLINE).pay(D(10), DECLINED)
    assert result.status is S.FAILED and result.reference is None


@pytest.mark.parametrize("card", [None, "", "12", "4242 4242 4242 424x", "4242424242424242424", "４２４２４２４２４２４２４２４２"])
def test_invalid_card(card):
    with pytest.raises(ValidationError):
        payment_creator_for(M.ONLINE).pay(D(10), card)


def test_cash_waits_until_completion():
    creator = payment_creator_for(M.CASH)
    assert creator.pay(D(10), None).status is S.PENDING
    assert creator.settle(S.PENDING) is S.PAID


def test_online_settle_keeps_status():
    assert payment_creator_for(M.ONLINE).settle(S.PAID) is S.PAID


@pytest.mark.parametrize(
    "method,before,after",
    [
        (M.ONLINE, S.PAID, S.REFUNDED),
        (M.ONLINE, S.FAILED, S.CANCELLED),
        (M.ONLINE, S.PENDING, S.CANCELLED),
        (M.CASH, S.PENDING, S.CANCELLED),
    ],
)
def test_refund(method, before, after):
    assert payment_creator_for(method).refund(before) is after
