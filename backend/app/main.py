from fastapi import APIRouter, FastAPI

from app.api.errors import register_error_handlers
from app.api.routers import account, auth, catalog, manager, orders

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    app = FastAPI(
        title="Food Delivery API",
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=None,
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
    api.include_router(manager.router)
    app.include_router(api)
    return app
