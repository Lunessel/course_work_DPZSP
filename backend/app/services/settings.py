from decimal import Decimal

from sqlalchemy.orm import Session

from app.domain.delivery import DeliveryTariff
from app.domain.loyalty import LoyaltyRules
from app.infrastructure.models import SettingsRow
from app.infrastructure.seed import ensure_settings


def load_settings(session: Session) -> SettingsRow:
    return ensure_settings(session)


def tariff_from(settings: SettingsRow) -> DeliveryTariff:
    return DeliveryTariff(
        base_fee=settings.base_fee,
        per_km=settings.per_km,
        express_factor=settings.express_factor,
        minutes_per_km=settings.minutes_per_km,
        express_time_factor=settings.express_time_factor,
    )


def loyalty_rules_from(settings: SettingsRow) -> LoyaltyRules:
    tiers = tuple(sorted((int(n), Decimal(str(p))) for n, p in settings.discount_tiers))
    return LoyaltyRules(settings.bonus_percent, settings.bonus_max_share, tiers)
