"""Schema-version guard.

The ORM targets migration EXPECTED_SCHEMA_VERSION. If the connected database is
older (migration not yet applied in the Supabase SQL Editor), DB-backed requests
fail fast with a clear 503 instead of SQL errors about missing columns. The check
is cached and re-run periodically, so the API recovers without a restart once the
migration has been applied.
"""

import logging
import threading
import time
from typing import Optional, Tuple

from sqlalchemy import text
from sqlalchemy.engine import Engine

logger = logging.getLogger("argus.db.schema")

EXPECTED_SCHEMA_VERSION = "0002_platform"
RECHECK_SECONDS = 30

_lock = threading.Lock()
_state: dict = {"ok": None, "version": None, "checked_at": 0.0}


def read_schema_version(engine: Engine) -> Optional[str]:
    with engine.connect() as conn:
        if engine.dialect.name == "postgresql":
            exists = conn.execute(text("select to_regclass('public.alembic_version')")).scalar()
            if not exists:
                return None
        return conn.execute(text("select version_num from alembic_version limit 1")).scalar()


def schema_status(engine: Engine) -> Tuple[bool, Optional[str]]:
    """(is_current, recorded_version). SQLite (tests) is created from the models and always current."""
    if engine.dialect.name == "sqlite":
        return True, EXPECTED_SCHEMA_VERSION
    now = time.monotonic()
    with _lock:
        if _state["ok"] is True or (_state["ok"] is False and now - _state["checked_at"] < RECHECK_SECONDS):
            return _state["ok"], _state["version"]
    try:
        version = read_schema_version(engine)
    except Exception as exc:  # connectivity problems are reported by the health check
        logger.warning("Schema version check failed: %s", type(exc).__name__)
        return False, None
    ok = version == EXPECTED_SCHEMA_VERSION
    with _lock:
        if ok and _state["ok"] is not True:
            logger.info("Database schema is at %s", version)
        elif not ok and _state["ok"] is not False:
            logger.error(
                "Database schema is at %r but %s is required. Run backend/migrations/sql/0002_platform.sql "
                "in the Supabase SQL Editor.", version, EXPECTED_SCHEMA_VERSION,
            )
        _state.update(ok=ok, version=version, checked_at=now)
    return ok, version
