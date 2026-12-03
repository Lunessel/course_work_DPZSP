# Сервіс доставки їжі

Веб-додаток для замовлення та доставки їжі з ресторанів і кафе.
Курсова робота з дисципліни «Документування програмного забезпечення та шаблони проектування».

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
```
