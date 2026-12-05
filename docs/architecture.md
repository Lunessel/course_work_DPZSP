# Архітектура

## Загальна схема

```
Браузер ──HTTP──► Next.js (3000) ──rewrite /api/*──► FastAPI (8000) ──► PostgreSQL
   └──────────────WebSocket /api/v1/ws──────────────────┘
```

- **Фронтенд** (Next.js, TypeScript, Tailwind) лише показує дані й надсилає дії. Він не має власних API-маршрутів із логікою і не звертається до БД. Запити `/api/*` проксіюються на бекенд. WebSocket підключається до бекенду напряму, бо rewrites Next.js його не проксіюють.
- **Бекенд** (FastAPI) містить усю бізнес-логіку й перевіряє ролі та права власності.
- **PostgreSQL** зберігає дані. Схемою керують міграції Alembic.

Бекенд працює одним процесом: WebSocket-з'єднання зберігаються в пам'яті ([`infrastructure/realtime.py`](../backend/app/infrastructure/realtime.py)).

## Шари бекенду

```
api  →  services  →  domain  ←  infrastructure
```

| Шар | Каталог | Відповідає за | Не знає про |
|---|---|---|---|
| **API** | [`app/api`](../backend/app/api) | HTTP-маршрути, схеми Pydantic, перевірку ролі (`require_role`), перетворення помилок на `{code, message, details}` | SQL, бізнес-правила |
| **Services** | [`app/services`](../backend/app/services) | сценарії використання: оформлення, оплата, переходи, призначення, адмінка; транзакції (`unit_of_work`), блокування, права власності | HTTP |
| **Domain** | [`app/domain`](../backend/app/domain) | сутності, правила й патерни: стани, стратегії, ціна, оплата, події, маршрут | фреймворки, БД, мережу |
| **Infrastructure** | [`app/infrastructure`](../backend/app/infrastructure) | моделі SQLAlchemy, репозиторії, хешування паролів, JWT, OSRM, WebSocket | HTTP-маршрути |

Домен оголошує інтерфейси (`abc.ABC`), а інфраструктура їх реалізує. Наприклад, `RouteProvider` реалізує `OsrmRouteAdapter`. `OrderRepository` перетворює рядки ORM на доменний `Order` і назад.

Правило залежностей перевіряє тест [`test_layering.py`](../backend/tests/unit/test_layering.py). Домен не може імпортувати `fastapi`, `sqlalchemy`, `pydantic`, `httpx` або зовнішні шари.

### Транзакції й конкурентність

- Кожен сценарій виконується в `unit_of_work`: commit при успіху, rollback при будь-якій помилці. Commit робить сервіс, а не залежність FastAPI, тож відповідь не повертається до запису.
- Кожен перехід стану, зміна зміни кур'єра, перепризначення й зміна ролі кур'єра починаються з `pg_advisory_xact_lock`. Блокування береться першим, щоб сценарії блокували ресурси в однаковому порядку й не могли зайти в дедлок. Завдяки цьому кур'єр не отримає двох замовлень, а замовлення й кур'єр, що з'явились одночасно, не «пропустять» одне одного.
- Додатковий захист на рівні БД:
  - частковий унікальний індекс `courier_id` для незавершених замовлень;
  - `UNIQUE (client_id, idempotency_key)` для повторних запитів;
  - `UNIQUE (order_id, kind)` для бонусних операцій;
  - умовний `UPDATE … WHERE balance >= points` при списанні бонусів.
- Повідомлення WebSocket накопичуються в сесії й надсилаються лише після commit. Після rollback вони відкидаються.

## SOLID

| Принцип | Приклад у коді |
|---|---|
| **S** — єдина відповідальність | `OrderWorkflowService` лише виконує перехід. Історію, сповіщення, бонуси й призначення роблять окремі спостерігачі ([`observers.py`](../backend/app/services/observers.py)). Кожен декоратор ціни додає один рядок чека. |
| **O** — відкритість/закритість | Новий спосіб доставки — новий підклас `DeliveryStrategy`. Новий алгоритм призначення — новий `CourierAssignmentStrategy`. Нова реакція на подію — новий `OrderObserver`. Наявний код не змінюється. |
| **L** — підстановка Лісков | Будь-який `PriceDecorator` можна підставити замість `PriceCalculator`. `StraightLineRouteProvider` замінює `OsrmRouteAdapter` у тестах без змін у сервісі. |
| **I** — розділення інтерфейсів | Інтерфейси вузькі: `RouteProvider.build`, `OrderObserver.on_status_changed`, `CourierAssignmentStrategy.choose`. Спостерігач не мусить знати про ціну, а стратегія — про БД. |
| **D** — інверсія залежностей | Домен залежить від абстракцій (`RouteProvider`, `PaymentProcessor`), а не від `httpx` чи SQLAlchemy. `OrderWorkflowService` отримує провайдер маршруту через конструктор (`routes=`). |

## GRASP

| Шаблон | Приклад у коді |
|---|---|
| **Information Expert** | `Order` сам знає, чи він з доставкою (`is_delivery`), як себе клонувати (`clone`) і як змінити статус (`perform`). `PriceBreakdown` рахує суму своїх рядків. |
| **Creator** | `OrderBuilder` створює `Order`, бо має всі його частини. `PaymentCreator` створює свій `PaymentProcessor`. |
| **Controller** | Сервіси сценаріїв (`CheckoutService`, `PaymentService`, `OrderWorkflowService`, `DispatchService`) приймають системні події від API й координують домен. |
| **Low Coupling** | Маршрути API не знають про SQL, а домен — про HTTP. Спостерігачі не знають один про одного. |
| **High Cohesion** | Кожен модуль домену має одну тему: `pricing.py` — ціна, `delivery.py` — доставка, `states.py` — переходи. |
| **Polymorphism** | Замість `if status == …` дію вибирає підклас `OrderState`. Замість `if method == "online"` обробника вибирає підклас `PaymentCreator`. |
| **Pure Fabrication** | `OrderRepository`, `unit_of_work` і `ConnectionManager` не є поняттями предметної області. Їх введено, щоб відокремити збереження й доставку повідомлень. |
| **Indirection** | `OrderEventPublisher` стоїть між зміною статусу та її наслідками. `FallbackRouteProvider` стоїть між сервісом і конкретним джерелом маршруту. |
| **Protected Variations** | Нестабільний зовнішній OSRM закрито інтерфейсом `RouteProvider` із запасною прямою лінією. Тарифи й правила лояльності винесено в налаштування адміна. |

## Фронтенд

- `src/app` — сторінки App Router за ролями: каталог і кабінет клієнта (`/account/*`), `/manager`, `/courier`, `/admin/*`.
- `src/lib/api.ts` — єдина точка запитів. Помилки бекенду приходять як `ApiError` з `code` і `message`.
- `src/lib/auth.tsx`, `cart.tsx`, `realtime.tsx` — контексти входу, кошика (`localStorage`) і WebSocket-сповіщень.
- `RequireRole` лише ховає розділи від інших ролей і підказує користувачеві. Права перевіряє API.

## Документи й діаграми

- [Патерни GoF](patterns.md)
- UML у [`docs/uml`](uml): [варіанти використання](uml/use-case.puml), [класи з кольорами патернів](uml/classes.puml), [стани замовлення](uml/order-states.puml), [ER-модель](uml/er.puml), [послідовність оформлення](uml/sequence-checkout.puml)
- Звірка діаграми класів із кодом: `python docs/uml/check_classes.py`
