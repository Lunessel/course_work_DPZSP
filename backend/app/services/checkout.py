from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.delivery import StandardDelivery, delivery_strategy_for
from app.domain.errors import ConflictError, NotFoundError, ValidationError
from app.domain.geo import GeoPoint, distance_km
from app.domain.enums import DeliveryType, OrderStatus
from app.domain.pricing import (
    BasePriceCalculator,
    BonusDecorator,
    DeliveryFeeDecorator,
    LoyaltyDiscountDecorator,
    PremiumDeliveryDecorator,
    PriceBreakdown,
    PriceCalculator,
)
from app.infrastructure.models import (
    AddressRow,
    DishRow,
    LoyaltyAccountRow,
    OrderRow,
    PremiumCardRow,
    RestaurantRow,
    UserRow,
)
from app.services.settings import load_settings, loyalty_rules_from, tariff_from

MAX_QUANTITY = 50


@dataclass(frozen=True)
class CartItem:
    dish_id: int
    quantity: int


@dataclass(frozen=True)
class QuoteRequest:
    restaurant_id: int
    items: list[CartItem]
    delivery_type: DeliveryType
    address_id: int | None = None
    bonus_points: int = 0


@dataclass(frozen=True)
class QuotedItem:
    dish_id: int
    name: str
    unit_price: Decimal
    quantity: int

    @property
    def line_total(self) -> Decimal:
        return self.unit_price * self.quantity


@dataclass(frozen=True)
class Quote:
    restaurant: RestaurantRow
    items: list[QuotedItem]
    price: PriceBreakdown
    eta_minutes: int
    address: AddressRow | None


class CheckoutService:
    def __init__(self, session: Session):
        self.session = session

    def quote(self, user: UserRow, request: QuoteRequest) -> Quote:
        """Prices a cart on the server from the current menu. Client prices are never trusted."""
        restaurant = self._restaurant(request.restaurant_id)
        items = self._items(restaurant, request.items)
        address = self._address(user, request)
        settings = load_settings(self.session)
        tariff = tariff_from(settings)

        km = 0.0
        if address is not None:
            km = distance_km(GeoPoint(restaurant.lat, restaurant.lng), GeoPoint(address.lat, address.lng))
        delivery = delivery_strategy_for(request.delivery_type, tariff).quote(km, restaurant.prep_minutes)

        calculator: PriceCalculator = BasePriceCalculator([(i.unit_price, i.quantity) for i in items])
        rules = loyalty_rules_from(settings)
        calculator = LoyaltyDiscountDecorator(calculator, rules.discount_for(self._completed_orders(user)))
        calculator = BonusDecorator(calculator, self._bonus_points(user, request), rules.bonus_max_share)
        calculator = DeliveryFeeDecorator(calculator, delivery.fee)
        if settings.premium_enabled and self._has_premium(user):
            standard_fee = StandardDelivery(tariff).quote(km, restaurant.prep_minutes).fee
            calculator = PremiumDeliveryDecorator(calculator, standard_fee)

        return Quote(restaurant, items, calculator.calculate(), delivery.minutes, address)

    def _restaurant(self, restaurant_id: int) -> RestaurantRow:
        restaurant = self.session.get(RestaurantRow, restaurant_id)
        if restaurant is None:
            raise NotFoundError("Заклад не знайдено")
        if not restaurant.is_active:
            raise ConflictError("Заклад зараз не приймає замовлення", code="restaurant_unavailable")
        return restaurant

    def _items(self, restaurant: RestaurantRow, cart: list[CartItem]) -> list[QuotedItem]:
        quantities: Counter[int] = Counter()
        for item in cart:
            quantities[item.dish_id] += item.quantity
        if any(q > MAX_QUANTITY for q in quantities.values()):
            raise ValidationError(f"Не більше {MAX_QUANTITY} однакових страв", code="too_many_items")

        dishes = {
            d.id: d
            for d in self.session.scalars(
                select(DishRow).where(DishRow.id.in_(quantities), DishRow.restaurant_id == restaurant.id)
            )
        }
        unknown = [dish_id for dish_id in quantities if dish_id not in dishes]
        if unknown:
            raise ValidationError(
                "У кошику є страви з іншого закладу", {"dish_ids": unknown}, code="unknown_dish"
            )
        unavailable = [d for d in dishes.values() if not d.is_available]
        if unavailable:
            raise ConflictError(
                "Деякі страви зараз недоступні",
                {"dishes": [{"id": d.id, "name": d.name} for d in sorted(unavailable, key=lambda d: d.id)]},
                code="dishes_unavailable",
            )
        return [
            QuotedItem(dish_id, dishes[dish_id].name, dishes[dish_id].price, quantity)
            for dish_id, quantity in quantities.items()
        ]

    def _address(self, user: UserRow, request: QuoteRequest) -> AddressRow | None:
        if request.delivery_type is DeliveryType.PICKUP:
            return None
        if request.address_id is None:
            raise ValidationError("Вкажіть адресу доставки", code="address_required")
        address = self.session.get(AddressRow, request.address_id)
        if address is None or address.user_id != user.id:
            raise NotFoundError("Адресу не знайдено")
        return address

    def _bonus_points(self, user: UserRow, request: QuoteRequest) -> int:
        if request.bonus_points == 0:
            return 0
        balance = self.session.scalar(
            select(LoyaltyAccountRow.balance).where(LoyaltyAccountRow.user_id == user.id)
        )
        if request.bonus_points > (balance or 0):
            raise ValidationError("Недостатньо бонусів", {"balance": balance or 0}, code="not_enough_bonus")
        return request.bonus_points

    def _completed_orders(self, user: UserRow) -> int:
        return self.session.scalar(
            select(func.count())
            .select_from(OrderRow)
            .where(OrderRow.client_id == user.id, OrderRow.status == OrderStatus.COMPLETED)
        )

    def _has_premium(self, user: UserRow) -> bool:
        expires_at = self.session.scalar(
            select(PremiumCardRow.expires_at).where(PremiumCardRow.user_id == user.id)
        )
        return expires_at is not None and expires_at > datetime.now(UTC)
