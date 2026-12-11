"""
Pytest configuration, isolated in-memory test database, and client fixtures.
Guarantees tests NEVER connect to or modify production or Supabase databases.
"""

import os

# Must be set before the app is imported: disables the scheduler, RAG warm-up and
# production-only startup checks.
os.environ["ENVIRONMENT"] = "test"
os.environ.setdefault("SCHEDULER_ENABLED", "false")
# Tests are hermetic: never pick up the developer's real Supabase project from backend/.env.
# (Auth tests enable it explicitly by patching settings.)
os.environ["SUPABASE_URL"] = ""
os.environ["SUPABASE_JWT_SECRET"] = ""

from typing import Generator
import pytest
from fastapi.testclient import TestClient
import sqlalchemy as sa
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool
from app.db.base import Base
from app.db.session import get_db
from app.main import app
import app.models as _models  # noqa: F401  -- registers every model on Base.metadata before create_all

# Isolated SQLite in-memory database with StaticPool
TEST_DATABASE_URL = "sqlite:///:memory:"

test_engine = sa.create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

# Enable SQLite foreign key enforcement
@sa.event.listens_for(test_engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    # Let SQLAlchemy (not pysqlite) control transactions so SAVEPOINTs work.
    dbapi_connection.isolation_level = None
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@sa.event.listens_for(test_engine, "begin")
def do_begin(conn):
    conn.exec_driver_sql("BEGIN")


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    """
    Creates all tables in the isolated in-memory database before running tests.
    """
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    """
    Yields an isolated database session per test with automatic rollback/clean slate.
    """
    connection = test_engine.connect()
    transaction = connection.begin()
    # Service-level commit()/rollback() only release/roll back a SAVEPOINT, so each
    # test still ends with a full rollback and tests stay isolated.
    session = TestingSessionLocal(bind=connection, join_transaction_mode="create_savepoint")

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """
    FastAPI TestClient fixture with dependency override for get_db.
    """
    def override_get_db() -> Generator[Session, None, None]:
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def _no_live_photon():
    """Tests never call the live Photon fallback; individual tests patch it when they need results."""
    from unittest.mock import AsyncMock, patch
    from app.services import osm_service
    osm_service._endpoint_down.clear()
    osm_service._geocode_cache.clear()
    with patch("app.services.osm_service._photon_elements", new_callable=AsyncMock, return_value=None), \
         patch("app.services.osm_service.BACKOFF_S", 0):
        yield
