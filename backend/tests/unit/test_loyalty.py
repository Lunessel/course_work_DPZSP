from decimal import Decimal as D

import pytest

from app.domain.loyalty import LoyaltyRules

RULES = LoyaltyRules(D(5), D("0.30"), ((5, D(3)), (15, D(5)), (30, D(10))))


@pytest.mark.parametrize("orders,percent", [(0, 0), (4, 0), (5, 3), (14, 3), (15, 5), (30, 10), (99, 10)])
def test_discount_grows_with_completed_orders(orders, percent):
    assert RULES.discount_for(orders) == D(percent)


def test_no_tiers_means_no_discount():
    assert LoyaltyRules(D(0), D(0), ()).discount_for(100) == 0


def test_earned_points_round_down():
    assert RULES.earned(D("219.99")) == 10
