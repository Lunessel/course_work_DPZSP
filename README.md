# Сервіс доставки їжі

Веб-додаток для замовлення та доставки їжі з ресторанів і кафе.
Курсова робота з дисципліни «Документування програмного забезпечення та шаблони проектування», варіант 8.

## Можливості

- **Клієнт:**
  - каталог із фільтрами (кухня, ціна, час доставки, рейтинг, пошук);
  - кошик, три види доставки, оплата онлайн або готівкою;
  - відстеження кур'єра на карті й сповіщення в реальному часі;
  - скасування й повтор замовлення, відгуки, улюблені заклади, адреси;
  - бонуси, знижка постійного клієнта, преміум-картка.
- **Менеджер закладу:** черга замовлень (прийняти, відхилити, готувати, готово, видати) і меню.
- **Кур'єр:** зміна, автоматичне призначення замовлення, забрати й доставити.
- **Адміністратор:**
  - заклади, кухні, користувачі й ролі;
  - усі замовлення й ручне перепризначення кур'єра;
  - тарифи, правила лояльності, алгоритм призначення.

## Знімки екрана

| | |
|---|---|
| ![Каталог](docs/screenshots/catalog.jpg) Каталог із фільтрами | ![Оформлення](docs/screenshots/checkout.jpg) Оформлення з розрахунком ціни |
| ![Відстеження](docs/screenshots/tracking.jpg) Кур'єр на карті (маршрут OSRM) | ![Менеджер](docs/screenshots/manager.jpg) Черга замовлень менеджера |
| ![Кур'єр](docs/screenshots/courier.jpg) Кабінет кур'єра | ![Адмін: замовлення](docs/screenshots/admin-orders.jpg) Адмін: перепризначення кур'єра |
| ![Адмін: користувачі](docs/screenshots/admin-users.jpg) Адмін: користувачі й ролі | |

## Патерни проектування

| Патерн | Де застосовано |
|---|---|
| State | статуси замовлення та допустимі переходи (`OrderState`) |
| Strategy | вартість і час доставки (`DeliveryStrategy`); вибір кур'єра (`CourierAssignmentStrategy`) |
| Decorator | ціна з рядками чека: знижка, бонуси, доставка, преміум (`PriceDecorator`) |
| Factory Method | обробник оплати (`PaymentCreator` → `PaymentProcessor`) |
| Observer | історія, сповіщення, бонуси й призначення після зміни статусу (`OrderEventPublisher`) |
| Builder | створення замовлення (`OrderBuilder`) |
| Prototype | повтор замовлення (`Order.clone()`) |
| Adapter | маршрут від OSRM (`OsrmRouteAdapter` → `RouteProvider`) |

Докладно: [docs/patterns.md](docs/patterns.md). Шари, SOLID і GRASP: [docs/architecture.md](docs/architecture.md).

## UML

Вихідні файли PlantUML і SVG лежать у [docs/uml](docs/uml).

| Діаграма | Файл |
|---|---|
| Варіанти використання | [use-case](docs/uml/use-case.svg) |
| Класи (патерни позначено кольорами) | [classes](docs/uml/classes.svg) |
| Стани замовлення | [order-states](docs/uml/order-states.svg) |
| Модель даних | [er](docs/uml/er.svg) |
| Послідовність: оформлення → оплата → прийняття → призначення | [sequence-checkout](docs/uml/sequence-checkout.svg) |

![Класи та патерни](docs/uml/classes.svg)

## Стек

- **Бекенд:** Python 3.13, FastAPI
- **Фронтенд:** Next.js 15, TypeScript, Tailwind CSS
- **База даних:** PostgreSQL 17

## Запуск через Docker

```bash
cp .env.example .env      # замініть JWT_SECRET на довгий випадковий рядок
docker compose up --build
```

| Сервіс | Адреса |
|---|---|
| Сайт | http://localhost:3000 |
| API | http://localhost:8000/api/v1 |
| Swagger | http://localhost:8000/api/v1/docs |
| WebSocket (сповіщення) | ws://localhost:8000/api/v1/ws |
| PostgreSQL | 127.0.0.1:5434 |

Браузер підключається до WebSocket напряму на порт 8000 (Next.js не проксіює WebSocket). Інша адреса задається змінною `NEXT_PUBLIC_WS_URL` під час збирання фронтенду.

Під час старту контейнер API застосовує міграції та додає демо-дані.

## Тестові акаунти

Пароль для всіх: `Passw0rd!` (лише для демонстрації).

| Роль | Email |
|---|---|
| Адміністратор | admin@example.com |
| Клієнт | client@example.com |
| Менеджер закладу | manager1@example.com … manager6@example.com |
| Кур'єр | courier1@example.com, courier2@example.com |

## Локальний запуск

База даних і файл `.env`:

```bash
cp .env.example .env
docker compose up -d db
```

Бекенд (Windows PowerShell; на Linux/macOS активація: `source .venv/bin/activate`):

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
alembic upgrade head
python -m app.infrastructure.seed
uvicorn app.main:create_app --factory --reload
```

Фронтенд в іншому терміналі:

```bash
cd frontend
npm install
npm run dev
```

## Тести

Інтеграційні тести створюють окрему базу `food_test` у контейнері `db`, тому він має бути запущений.

```bash
cd backend && pytest
cd frontend && npm run lint && npx tsc --noEmit && npm run build
python docs/uml/check_classes.py   # кожен клас з діаграми класів існує в коді
```

- **Юніт-тести:**
  - усі патерни, зокрема кожна пара «стан × дія»;
  - перевірка, що домен не імпортує фреймворки.
- **Інтеграційні тести на PostgreSQL:**
  - повний шлях замовлення й права ролей;
  - ідемпотентність, конкурентне призначення кур'єра й паралельна оплата;
  - адмін-панель.

## Структура

```
backend/
  app/
    api/             маршрути FastAPI, схеми, перевірка ролей
    services/        сценарії: оформлення, оплата, переходи, призначення, адмінка
    domain/          сутності й патерни без залежностей від фреймворків
    infrastructure/  SQLAlchemy, репозиторії, JWT, OSRM, WebSocket, демо-дані
  migrations/        Alembic
  tests/             unit/ та integration/
frontend/
  src/app/           сторінки: каталог, кабінет, /manager, /courier, /admin
  src/components/    спільні компоненти (карта, форми, кошик, сповіщення)
  src/lib/           API-клієнт, авторизація, кошик, WebSocket, типи
docs/
  patterns.md, architecture.md
  uml/               PlantUML і SVG
```
