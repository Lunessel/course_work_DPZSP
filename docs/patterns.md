# GoF-патерни в проєкті

У проєкті застосовано вісім патернів GoF. Strategy використано двічі: для доставки й для призначення кур'єра. Класи кожного патерну позначено окремим кольором на [діаграмі класів](uml/classes.puml).

| Патерн | Тип | Де | Що вирішує |
|---|---|---|---|
| [State](#state) | поведінковий | `OrderState` | які дії допустимі в кожному статусі замовлення |
| [Strategy](#strategy) | поведінковий | `DeliveryStrategy`, `CourierAssignmentStrategy` | вартість і час доставки; вибір кур'єра |
| [Decorator](#decorator) | структурний | `PriceCalculator`, `PriceDecorator` | ціна з рядками чека: знижка, бонуси, доставка, преміум |
| [Factory Method](#factory-method) | породжувальний | `PaymentCreator` → `PaymentProcessor` | обробник оплати за способом оплати |
| [Observer](#observer) | поведінковий | `OrderEventPublisher`, `OrderObserver` | реакції на зміну статусу |
| [Builder](#builder) | породжувальний | `OrderBuilder` | покрокове створення коректного замовлення |
| [Prototype](#prototype) | породжувальний | `Order.clone()` | повтор замовлення |
| [Adapter](#adapter) | структурний | `RouteProvider` ← `OsrmRouteAdapter` | маршрут від зовнішнього сервісу OSRM |

Як патерни працюють разом під час одного замовлення:

```
Builder або Prototype → Strategy (доставка) і Decorator (ціна) → Factory Method (оплата)
→ State (переходи) → Observer (історія, сповіщення, бонуси, призначення) → Strategy (кур'єр)
→ Adapter (маршрут під час забирання)
```

Хід викликів показано на [діаграмі послідовності](uml/sequence-checkout.puml).

---

## State

**Файли:** [`domain/orders/states.py`](../backend/app/domain/orders/states.py), [`Order.perform`](../backend/app/domain/orders/entities.py)

**Проблема.** Замовлення має вісім статусів і дев'ять дій: прийняти, відхилити, готувати, забрати, скасувати тощо. Якщо перевіряти все це в сервісах через `if status == ... and action == ...`, правила розпорошуються по коду. Тоді легко, наприклад, дозволити скасувати замовлення, яке вже везуть.

**Рішення.** Абстрактний `OrderState` оголошує всі дії, і за замовчуванням кожна з них кидає `InvalidTransition`. Кожен статус має свій підклас (`NewState`, `ReadyState`, …), який перевизначає лише дозволені дії. `ReadyState` додатково розрізняє доставку й самовивіз: `pick_up` можливий лише з кур'єром, `hand_over` лише для самовивозу. `Order.perform(action)` бере стан через `state_for(status)` і делегує йому дію. Окремий шар вирішує, хто має право на дію: менеджер, клієнт чи кур'єр. Це задає `ROLE_ACTIONS` у [`services/workflow.py`](../backend/app/services/workflow.py).

**Чому State.** Таблиця переходів (розділ 6 специфікації) один до одного лягає на класи станів. Новий статус додається новим класом, і перевірки в сервісах змінювати не треба. Юніт-тести перебирають усі пари «стан × дія».

## Strategy

**Файли:** [`domain/delivery.py`](../backend/app/domain/delivery.py), [`domain/couriers.py`](../backend/app/domain/couriers.py)

**Проблема 1: доставка.** Стандартна доставка, експрес і самовивіз рахують вартість і час по-різному. **Рішення:** `DeliveryStrategy.quote(km, prep_minutes)` з реалізаціями `StandardDelivery`, `ExpressDelivery` і `PickupDelivery`. Тарифи (`DeliveryTariff`) беруться з налаштувань адміна. Потрібну стратегію повертає `delivery_strategy_for(kind, tariff)`.

**Проблема 2: призначення кур'єра.** Адмін обирає правило: найближчий до закладу кур'єр або той, у кого найменше доставок за зміну. **Рішення:** `CourierAssignmentStrategy.choose(candidates, target)` з реалізаціями `NearestCourierStrategy` і `LeastLoadedCourierStrategy`. `DispatchService` при кожному призначенні читає алгоритм із налаштувань, тож зміна діє з наступного замовлення.

**Чому Strategy.** Алгоритми взаємозамінні й мають однаковий інтерфейс. Клієнтський код (`CheckoutService`, `DispatchService`) не знає, який саме з них працює. Стратегії не залежать від БД і тестуються окремо.

## Decorator

**Файли:** [`domain/pricing.py`](../backend/app/domain/pricing.py), збирання ланцюжка в [`CheckoutService._price`](../backend/app/services/checkout.py)

**Проблема.** Ціна замовлення складається поетапно, і кожен етап додає рядок чека. Частина етапів вмикається за умовами: знижка є лише в постійних клієнтів, бонуси — лише якщо клієнт їх списує, преміум — лише з активною карткою. Порядок важливий: страви → знижка → бонуси → доставка → преміум.

**Рішення.** `PriceCalculator.calculate() -> PriceBreakdown` — спільний інтерфейс. `BasePriceCalculator` рахує страви. `PriceDecorator` загортає інший калькулятор (`_inner`), бере його результат і додає свій рядок:

```python
calculator = BasePriceCalculator(items)
calculator = LoyaltyDiscountDecorator(calculator, discount_percent)
calculator = BonusDecorator(calculator, bonus_points, max_share)
calculator = DeliveryFeeDecorator(calculator, delivery.fee)
if premium_active:
    calculator = PremiumDeliveryDecorator(calculator, standard_fee)
price = calculator.calculate()
```

**Чому Decorator.** Обов'язки нашаровуються під час виконання й комбінуються незалежно. Варіанти через спадкування («ціна зі знижкою й преміумом» тощо) дали б вибух підкласів. Кожен декоратор має одну відповідальність і окремий тест.

**Класовий Decorator і `@decorator` у Python — різні речі.**

| | GoF Decorator (тут) | Python `@decorator` |
|---|---|---|
| Що загортає | **об'єкт** під час виконання | **функцію або клас** під час визначення |
| Механізм | композиція: об'єкт з тим самим інтерфейсом тримає посилання на інший | функція вищого порядку повертає нову функцію |
| Коли збирається | динамічно, за даними (є знижка? є преміум?) | один раз при імпорті модуля |
| Приклад у проєкті | `BonusDecorator(LoyaltyDiscountDecorator(BasePriceCalculator(...)))` | `@router.get(...)`, `@dataclass`, `@property` |

Синтаксис `@` — це лише зручний запис `f = decorator(f)`. Він не створює ланцюжка об'єктів зі спільним інтерфейсом, тому патерном GoF Decorator не є.

## Factory Method

**Файли:** [`domain/payments.py`](../backend/app/domain/payments.py), використання в [`services/payments.py`](../backend/app/services/payments.py) і [`services/workflow.py`](../backend/app/services/workflow.py)

**Проблема.** Онлайн-оплата й готівка поводяться по-різному. Онлайн-платіж проводиться карткою одразу (з імітацією відмови для тестової картки) і повертається при скасуванні. Готівка фіксується лише після завершення замовлення. Сервіси не повинні розгалужуватись за способом оплати.

**Рішення.** Абстрактний творець `PaymentCreator` має фабричний метод `create_processor()` і загальні операції `pay`, `settle` і `refund`, які працюють через створений продукт. `OnlinePaymentCreator` створює `OnlinePaymentProcessor`, а `CashPaymentCreator` — `CashPaymentProcessor`. Потрібного творця повертає `payment_creator_for(method)`.

**Чому Factory Method.** Логіка творця однакова, а підкласи вирішують лише, який продукт створити. Новий спосіб оплати додається парою «творець + обробник» без змін у сервісах.

## Observer

**Файли:** [`domain/orders/events.py`](../backend/app/domain/orders/events.py), [`services/observers.py`](../backend/app/services/observers.py)

**Проблема.** Після зміни статусу треба:
- записати історію;
- надіслати сповіщення;
- нарахувати або повернути бонуси;
- призначити чи звільнити кур'єра.

Якщо робити все це в `OrderWorkflowService`, сервіс знатиме про всі підсистеми й порушить SRP.

**Рішення.** `Order.change_status` лише додає подію `OrderStatusChanged`. Після переходу сервіс передає події в `OrderEventPublisher`. Той сповіщає підписаних `OrderObserver`: `HistoryObserver`, `NotificationObserver`, `LoyaltyObserver` і `CourierAssignmentObserver`. Підписку задає `build_publisher()`.
- Спостерігачі, що пишуть у БД, працюють у тій самій транзакції. Якщо будь-який з них впаде, весь перехід відкотиться.
- Повідомлення WebSocket потрапляють у чергу сесії й надсилаються лише після `COMMIT`.

**Чому Observer.** Нові реакції на події додаються новим спостерігачем, а стан і сервіс переходів лишаються незмінними.

## Builder

**Файл:** [`domain/orders/builder.py`](../backend/app/domain/orders/builder.py)

**Проблема.** Замовлення має багато частин: клієнт, заклад, страви, доставка з адресою, оплата, ціна. Конструктор із десятком параметрів незручний. Крім того, частини треба звірити між собою: доставка потребує адреси, а сума страв у чеку має збігатися з позиціями.

**Рішення.** `OrderBuilder` збирає частини ланцюжком `for_client().from_restaurant().add_item()….with_delivery().paid_by().priced()`. `build()` перевіряє узгодженість і лише тоді створює `Order` з правильним початковим статусом: `AWAITING_PAYMENT` для онлайн-оплати, `NEW` для готівки.

**Чому Builder.** Некоректне замовлення взагалі не може існувати, а код оформлення читається як опис кроків.

## Prototype

**Файл:** [`Order.clone()` і `Order.reprice()`](../backend/app/domain/orders/entities.py), використання в [`CheckoutService.repeat`](../backend/app/services/checkout.py)

**Проблема.** «Повторити замовлення» має створити нове замовлення з тим самим вибором клієнта, але без ідентичності, кур'єра, маршруту, часу й подій старого.

**Рішення.** `clone()` копіює лише вибір клієнта (заклад, страви, доставку, адресу, оплату) і виставляє початковий статус. `reprice()` замінює ціни на актуальні. Якщо страва недоступна або заклад закрито, сервіс повертає 409 зі списком.

**Чому Prototype.** Об'єкт сам знає, які поля можна копіювати, тож сервісу не треба повторювати цю логіку. Копія проходить той самий шлях збереження, що й нове замовлення.

## Adapter

**Файли:** [`domain/routing.py`](../backend/app/domain/routing.py) (цільовий інтерфейс), [`infrastructure/osrm.py`](../backend/app/infrastructure/osrm.py) (адаптери)

**Проблема.** Маршрут для карти дає публічний сервіс OSRM. Його API несумісне з доменом: HTTP, GeoJSON із порядком `[lng, lat]`, секунди й метри. Домену не можна залежати від `httpx` і формату OSRM.

**Рішення.** Домен оголошує `RouteProvider.build(start, end) -> Route`.
- `OsrmRouteAdapter` реалізує його: викликає OSRM і перетворює відповідь на `Route`.
- `StraightLineRouteProvider` будує пряму лінію й працює як запасний варіант.
- `FallbackRouteProvider` пробує основний провайдер, а при `RouteUnavailable` переходить на запасний. Такий маршрут позначено як «орієнтовний».

**Чому Adapter.** Зовнішній інтерфейс приводиться до потрібного доменові, а заміна OSRM на інший сервіс торкнеться лише одного класу. У тестах мережу не викликають: підставляється `StraightLineRouteProvider`.
