from pathlib import Path

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.infrastructure.db import SessionLocal, engine
from app.infrastructure.models import Base
from app.infrastructure.seed import ensure_settings
from app.domain.routing import StraightLineRouteProvider
from app.main import create_app
from tests.conftest import TEST_DATABASE_URL
from tests.factories import PASSWORD
from tests.integration.world import World

BACKEND = Path(__file__).parents[2]


def _create_test_database() -> None:
    url = make_url(TEST_DATABASE_URL)
    if not url.database.endswith("_test"):
        raise RuntimeError("Test database name must end with _test")
    admin = url.set(drivername="postgresql", database="postgres")
    with psycopg.connect(
        admin.render_as_string(hide_password=False), autocommit=True, connect_timeout=5
    ) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (url.database,))
        if not exists.fetchone():
            conn.execute(f'CREATE DATABASE "{url.database}"')


@pytest.fixture(scope="session")
def database():
    _create_test_database()
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    command.upgrade(config, "head")
    yield
    engine.dispose()


@pytest.fixture
def session(database):
    # TRUNCATE instead of rolling back: later tests use several threads and sessions.
    tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    db = SessionLocal()
    settings = ensure_settings(db)
    # Loyalty is off unless a test turns it on, so prices in other tests stay simple.
    settings.bonus_percent = settings.bonus_max_share = 0
    settings.discount_tiers = []
    settings.premium_enabled = False
    db.commit()
    yield db
    db.rollback()
    db.close()


@pytest.fixture
def app(session):
    return create_app()


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def login_as(app):
    """Returns a separate logged-in client for the given user."""
    clients = []

    def login(user) -> TestClient:
        test_client = TestClient(app)
        response = test_client.post(
            "/api/v1/auth/login", json={"email": user.email, "password": PASSWORD}
        )
        assert response.status_code == 200, response.text
        clients.append(test_client)
        return test_client

    yield login
    for test_client in clients:
        test_client.close()


@pytest.fixture
def world(session, login_as):
    return World(session, login_as)


@pytest.fixture(autouse=True)
def no_network_routes(monkeypatch):
    """Tests never call the real OSRM: routes are straight lines."""
    monkeypatch.setattr("app.services.workflow.default_route_provider", StraightLineRouteProvider)
