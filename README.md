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
| PostgreSQL | localhost:5434 |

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
uvicorn app.main:create_app --factory --reload
```

Фронтенд в іншому терміналі:

```bash
cd frontend
npm install
npm run dev
```

## Тести

```bash
cd backend && pytest
cd frontend && npm run lint && npx tsc --noEmit && npm run build
```
