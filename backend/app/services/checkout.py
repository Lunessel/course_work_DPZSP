from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.delivery import StandardDelivery, delivery_strategy_for
from app.domain.errors import ConflictError, NotFoundError, ValidationError
from app.domain.geo import GeoPoint, distance_km
from app.domain.orders.builder import OrderBuilder
from app.domain.orders.entities import Order, OrderItem
from app.domain.enums import DeliveryType, OrderStatus, PaymentMethod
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
    BonusKind,
    BonusTransactionRow,
    DishRow,
    LoyaltyAccountRow,
    OrderRow,
    PremiumCardRow,
    RestaurantRow,
    UserRow,
)
from app.infrastructure.repositories import OrderRepository
from app.infrastructure.unit_of_work import unit_of_work
from app.services.observers import build_publisher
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
class PlaceOrderRequest:
    restaurant_id: int
    items: list[CartItem]
    delivery_type: DeliveryType
    payment_method: PaymentMethod
    address_id: int | None = None
    bonus_points: int = 0

    def to_quote(self) -> QuoteRequest:
        return QuoteRequest(
            self.restaurant_id, self.items, self.delivery_type, self.address_id, self.bonus_points
        )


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
        self.orders = OrderRepository(session)

    def place(
        self, user: UserRow, request: PlaceOrderRequest, idempotency_key: str | None = None
    ) -> Order:
        """Creates an order. Repeating a request with the same key returns the same order."""
        return self._create(user, idempotency_key, lambda: self._build(user, request))

    def repeat(self, user: UserRow, order_id: int, idempotency_key: str | None = None) -> Order:
        """Places the same order again (GoF Prototype) at today's prices, without spending points.

        The address, delivery and payment are taken from the original order.
        Unavailable dishes or a closed restaurant -> 409 and nothing is created.
        """
        return self._create(user, idempotency_key, lambda: self._repeat_draft(user, order_id))

    def _repeat_draft(self, user: UserRow, order_id: int) -> Order:
        source = self.orders.get(order_id)
        if source.client_id != user.id:
            raise NotFoundError("Замовлення не знайдено")
        draft = source.clone()
        restaurant = self._restaurant(draft.restaurant_id)
        items = self._items(restaurant, [CartItem(i.dish_id, i.quantity) for i in draft.items])
        price, minutes = self._price(user, restaurant, items, draft.delivery_type, draft.address_point, 0)
        draft.reprice([OrderItem(i.dish_id, i.name, i.unit_price, i.quantity) for i in items], price, minutes)
        return draft

    def _create(self, user: UserRow, idempotency_key: str | None, make: Callable[[], Order]) -> Order:
        """Shared by place and repeat: idempotency, saving, points, payment row, creation event."""
        if idempotency_key and (existing := self.orders.find_by_key(user.id, idempotency_key)):
            return existing
        try:
            with unit_of_work(self.session):
                order = make()
                order.idempotency_key = idempotency_key
                self.orders.add(order)
                self._spend_bonus(user, order)
                order.record_created()
                build_publisher(self.session, user.id).publish_all(order.pull_events())
        except IntegrityError:
            # A parallel request with the same key won the race: return its order.
            if idempotency_key and (existing := self.orders.find_by_key(user.id, idempotency_key)):
                return existing
            raise
        return order

    def _build(self, user: UserRow, request: PlaceOrderRequest) -> Order:
        quote = self.quote(user, request.to_quote())
        builder = OrderBuilder().for_client(user.id).from_restaurant(quote.restaurant.id)
        for item in quote.items:
            builder.add_item(item.dish_id, item.name, item.unit_price, item.quantity)
        address = quote.address
        return (
            builder.with_delivery(
                request.delivery_type,
                address.text if address else None,
                GeoPoint(address.lat, address.lng) if address else None,
            )
            .paid_by(request.payment_method)
            .priced(quote.price, quote.eta_minutes)
            .build()
        )

    def _spend_bonus(self, user: UserRow, order: Order) -> None:
        points = order.price.bonus_spent
        if points == 0:
            return
        # Conditional UPDATE: two parallel orders cannot spend the same balance twice.
        spent = self.session.execute(
            update(LoyaltyAccountRow)
            .where(LoyaltyAccountRow.user_id == user.id, LoyaltyAccountRow.balance >= points)
            .values(balance=LoyaltyAccountRow.balance - points)
        ).rowcount
        if spent == 0:
            raise ValidationError("Недостатньо бонусів", code="not_enough_bonus")
        self.session.add(
            BonusTransactionRow(user_id=user.id, order_id=order.id, amount=-points, kind=BonusKind.SPEND)
        )

    def quote(self, user: UserRow, request: QuoteRequest) -> Quote:
        """Prices a cart on the server from the current menu. Client prices are never trusted."""
        restaurant = self._restaurant(request.restaurant_id)
        items = self._items(restaurant, request.items)
        address = self._address(user, request)
        point = None if address is None else GeoPoint(address.lat, address.lng)
        bonus = self._bonus_points(user, request)
        price, minutes = self._price(user, restaurant, items, request.delivery_type, point, bonus)
        return Quote(restaurant, items, price, minutes, address)

    def _price(
        self,
        user: UserRow,
        restaurant: RestaurantRow,
        items: list[QuotedItem],
        delivery_type: DeliveryType,
        point: GeoPoint | None,
        bonus_points: int,
    ) -> tuple[PriceBreakdown, int]:
        """The decorator chain: dishes -> discount -> points -> delivery -> premium."""
        settings = load_settings(self.session)
        tariff = tariff_from(settings)
        km = 0.0 if point is None else distance_km(GeoPoint(restaurant.lat, restaurant.lng), point)
        delivery = delivery_strategy_for(delivery_type, tariff).quote(km, restaurant.prep_minutes)

        calculator: PriceCalculator = BasePriceCalculator([(i.unit_price, i.quantity) for i in items])
        rules = loyalty_rules_from(settings)
        calculator = LoyaltyDiscountDecorator(calculator, rules.discount_for(self._completed_orders(user)))
        calculator = BonusDecorator(calculator, bonus_points, rules.bonus_max_share)
        calculator = DeliveryFeeDecorator(calculator, delivery.fee)
        if settings.premium_enabled and self._has_premium(user):
            standard_fee = StandardDelivery(tariff).quote(km, restaurant.prep_minutes).fee
            calculator = PremiumDeliveryDecorator(calculator, standard_fee)
        return calculator.calculate(), delivery.minutes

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
