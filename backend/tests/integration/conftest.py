from pathlib import Path

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.infrastructure.db import SessionLocal, engine
from app.infrastructure.models import Base
from app.infrastructure.seed import ensure_settings
from tests.conftest import TEST_DATABASE_URL

BACKEND = Path(__file__).parents[2]


def _create_test_database() -> None:
    url = make_url(TEST_DATABASE_URL)
    if not url.database.endswith("_test"):
        raise RuntimeError("Test database name must end with _test")
    admin = url.set(drivername="postgresql", database="postgres")
    with psycopg.connect(admin.render_as_string(hide_password=False), autocommit=True) as conn:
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
    ensure_settings(db)
    db.commit()
    yield db
    db.rollback()
    db.close()
