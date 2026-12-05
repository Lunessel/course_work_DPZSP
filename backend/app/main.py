import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from app.api.errors import register_error_handlers
from app.api.routers import (
    account,
    admin,
    auth,
    catalog,
    courier,
    loyalty,
    manager,
    notifications,
    orders,
    realtime,
)
from app.infrastructure import realtime as realtime_delivery

API_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Worker threads hand WebSocket messages to this loop after a commit.
    realtime_delivery.manager.bind(asyncio.get_running_loop())
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Food Delivery API",
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=None,
        lifespan=lifespan,
    )
    register_error_handlers(app)

    api = APIRouter(prefix=API_PREFIX)

    @api.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    api.include_router(auth.router)
    api.include_router(catalog.router)
    api.include_router(orders.router)
    api.include_router(account.router)
    api.include_router(loyalty.router)
    api.include_router(manager.router)
    api.include_router(courier.router)
    api.include_router(admin.router)
    api.include_router(notifications.router)
    api.include_router(realtime.router)
    app.include_router(api)
    return app
