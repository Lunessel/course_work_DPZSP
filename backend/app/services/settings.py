from sqlalchemy.orm import Session

from app.domain.delivery import DeliveryTariff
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
