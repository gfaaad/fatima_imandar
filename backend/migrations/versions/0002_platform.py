"""Platform: workspaces/roles, workflow state, audit, notifications, market data,
regulatory monitoring, documents, simulations, risk, reports, RLS.

Revision ID: 0002_platform
Revises: 0001_baseline
Create Date: 2026-12-11

The SQL lives in migrations/sql/0002_platform.sql, the same file you run in the
Supabase SQL Editor, so both paths apply identical DDL. Alembic executes only the
part between the ALEMBIC BODY markers (it manages the transaction and the
alembic_version row itself).
"""
from pathlib import Path

from alembic import op

revision = "0002_platform"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None

SQL_FILE = Path(__file__).resolve().parents[1] / "sql" / "0002_platform.sql"


def _body() -> str:
    text = SQL_FILE.read_text(encoding="utf-8")
    start = text.index("-- >>> ALEMBIC BODY START")
    end = text.index("-- >>> ALEMBIC BODY END")
    return text[start:end]


def upgrade() -> None:
    op.execute(_body())


def downgrade() -> None:
    text = SQL_FILE.read_text(encoding="utf-8")
    block = text[text.index("-- ROLLBACK"):]
    statements = "\n".join(
        line[3:] for line in block.splitlines()
        if line.startswith("-- ") and not line.startswith("-- =") and "begin;" not in line
        and "commit;" not in line and "alembic_version" not in line
        and not line.startswith("-- ROLLBACK") and not line.startswith("-- Use only")
        and not line.startswith("-- and roles")
    )
    op.execute(statements)
