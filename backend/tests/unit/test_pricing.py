from decimal import Decimal as D

from app.domain.pricing import (
    BasePriceCalculator,
    BonusDecorator,
    DeliveryFeeDecorator,
    LineKind,
    LoyaltyDiscountDecorator,
    PremiumDeliveryDecorator,
)


def base():
    return BasePriceCalculator([(D("100"), 2), (D("50"), 2)])  # 300


def full(points):
    calculator = LoyaltyDiscountDecorator(base(), percent=D(10))  # -30 => 270
    calculator = BonusDecorator(calculator, requested=points, max_share=D("0.30"))  # cap 81
    calculator = DeliveryFeeDecorator(calculator, fee=D("105"))
    return PremiumDeliveryDecorator(calculator, standard_fee=D("70")).calculate()


def test_full_chain():
    breakdown = full(50)
    assert breakdown.food_total == D("220.00")
    assert breakdown.bonus_spent == 50
    assert breakdown.total == D("255.00")
    assert [line.kind for line in breakdown.lines] == [
        LineKind.ITEMS,
        LineKind.DISCOUNT,
        LineKind.BONUS,
        LineKind.DELIVERY,
        LineKind.PREMIUM,
    ]


def test_bonus_is_capped_by_share_of_food():
    assert full(1000).bonus_spent == 81


def test_premium_never_exceeds_delivery_fee():
    calculator = PremiumDeliveryDecorator(DeliveryFeeDecorator(base(), D("0")), D("70"))
    assert calculator.calculate().total == D("300.00")


def test_zero_amounts_add_no_lines():
    calculator = BonusDecorator(LoyaltyDiscountDecorator(base(), D(0)), requested=0, max_share=D("0.3"))
    assert len(calculator.calculate().lines) == 1


def test_discount_is_rounded_half_up():
    breakdown = LoyaltyDiscountDecorator(BasePriceCalculator([(D("0.05"), 1)]), D(10)).calculate()
    assert breakdown.amount(LineKind.DISCOUNT) == D("-0.01")


def test_decorators_can_be_combined_in_any_subset():
    breakdown = DeliveryFeeDecorator(base(), D("40")).calculate()
    assert breakdown.total == D("340.00") and breakdown.food_total == D("300.00")
