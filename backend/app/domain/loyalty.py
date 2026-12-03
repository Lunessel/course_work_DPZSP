from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class LoyaltyRules:
    bonus_percent: Decimal
    bonus_max_share: Decimal
    tiers: tuple[tuple[int, Decimal], ...]  # (completed orders needed, discount percent)

    def discount_for(self, completed_orders: int) -> Decimal:
        return max(
            (percent for needed, percent in self.tiers if completed_orders >= needed),
            default=Decimal(0),
        )

    def earned(self, food_total: Decimal) -> int:
        return int(food_total * self.bonus_percent / 100)
