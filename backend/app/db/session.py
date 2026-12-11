"""
Database engine, sessionmaker, and dependency injection setup.
Configured for PostgreSQL / Supabase with connection pooling and cleanup.
"""

import logging
from typing import Generator, Optional, Tuple
from fastapi import HTTPException, status
from sqlalchemy import create_engine, text

from app.core.errors import AppError
from app.db.schema_guard import EXPECTED_SCHEMA_VERSION, schema_status
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker, Session
from app.core.config import settings

logger = logging.getLogger(__name__)

_engine: Optional[Engine] = None
_SessionFactory: Optional[sessionmaker] = None


def get_engine() -> Optional[Engine]:
    """
    Lazily creates and caches the SQLAlchemy Engine instance.
    Uses pool_pre_ping=True to prevent stale connections with Supabase.
    """
    global _engine, _SessionFactory
    if _engine is None and settings.is_database_configured:
        try:
            database_url = settings.sync_database_url
            connect_args = {}
            # If using SQLite for testing, allow check_same_thread=False
            if database_url.startswith("sqlite"):
                connect_args["check_same_thread"] = False

            _engine = create_engine(
                database_url,
                pool_pre_ping=True,
                echo=False,
                connect_args=connect_args,
            )
            _SessionFactory = sessionmaker(autocommit=False, autoflush=False, bind=_engine)
            logger.info("SQLAlchemy database engine initialized successfully.")
        except Exception as exc:
            logger.error("Failed to initialize database engine: %s", type(exc).__name__)
            _engine = None
            _SessionFactory = None
    return _engine


def get_session_factory() -> Optional[sessionmaker]:
    """
    Returns the configured sessionmaker.
    """
    global _SessionFactory
    if _SessionFactory is None:
        get_engine()
    return _SessionFactory


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency that provides a transactional SQLAlchemy database session.
    Automatically commits or rolls back and closes the session upon request completion.
    """
    if not settings.is_database_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection is not configured. Please configure a valid DATABASE_URL in backend/.env",
        )

    factory = get_session_factory()
    if factory is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database engine could not be initialized.",
        )

    ok, version = schema_status(get_engine())
    if not ok:
        raise AppError(
            f"Database migration pending: schema is at {version or 'baseline'}, "
            f"this version of ARGUS requires {EXPECTED_SCHEMA_VERSION}. Apply "
            "backend/migrations/sql/0002_platform.sql in the Supabase SQL Editor.",
            503,
            "migration_pending",
        )

    db: Session = factory()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_database_connection() -> Tuple[bool, str]:
    """
    Pings the database with a lightweight `SELECT 1` query to test live connectivity.
    Returns (healthy: bool, message: str) without exposing sensitive credentials.
    """
    if not settings.is_database_configured:
        return False, "DATABASE_URL is not configured or contains default placeholder credentials"

    engine = get_engine()
    if engine is None:
        return False, "Failed to initialize database engine"

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, "Database connection is healthy and responsive"
    except Exception as exc:
        error_name = type(exc).__name__
        logger.warning("Database health check failed: %s", error_name)
        return False, f"Database connectivity error: {error_name}"
