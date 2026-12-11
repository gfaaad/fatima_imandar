"""ORM models for tables added by migration 0002_platform.

Foreign keys to auth.users are enforced in Postgres (see migrations/sql) but not
declared here, so the models also work on the SQLite test database.
"""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

ROLES = ("viewer", "analyst", "admin", "owner")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(sa.Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _ts(nullable: bool = False) -> Mapped[datetime]:
    return mapped_column(sa.DateTime(timezone=True), default=None if nullable else _now, nullable=nullable)


class Workspace(Base):
    __tablename__ = "workspaces"
    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(sa.Text, nullable=False)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(sa.Uuid(as_uuid=True))
    created_at: Mapped[datetime] = _ts()
    updated_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)


class WorkspaceMember(Base):
    __tablename__ = "workspace_members"
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid(as_uuid=True), primary_key=True)
    role: Mapped[str] = mapped_column(sa.Text, nullable=False)
    invited_by: Mapped[Optional[uuid.UUID]] = mapped_column(sa.Uuid(as_uuid=True))
    created_at: Mapped[datetime] = _ts()

    __table_args__ = (sa.CheckConstraint("role in ('owner','admin','analyst','viewer')", name="workspace_members_role_check"),)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(sa.BigInteger().with_variant(sa.Integer, "sqlite"), primary_key=True, autoincrement=True)
    workspace_id: Mapped[Optional[uuid.UUID]] = mapped_column(sa.Uuid(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"))
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(sa.Uuid(as_uuid=True))
    action: Mapped[str] = mapped_column(sa.Text, nullable=False)
    entity_type: Mapped[str] = mapped_column(sa.Text, nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(sa.Text)
    changes: Mapped[Dict[str, Any]] = mapped_column(sa.JSON, default=dict, nullable=False)
    request_id: Mapped[Optional[str]] = mapped_column(sa.Text)
    created_at: Mapped[datetime] = _ts()


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid(as_uuid=True), nullable=False, index=True)
    workspace_id: Mapped[Optional[uuid.UUID]] = mapped_column(sa.Uuid(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"))
    category: Mapped[str] = mapped_column(sa.Text, nullable=False)
    severity: Mapped[str] = mapped_column(sa.Text, default="info", nullable=False)
    title: Mapped[str] = mapped_column(sa.Text, nullable=False)
    message: Mapped[str] = mapped_column(sa.Text, nullable=False)
    link: Mapped[Optional[str]] = mapped_column(sa.Text)
    entity_type: Mapped[Optional[str]] = mapped_column(sa.Text)
    entity_id: Mapped[Optional[str]] = mapped_column(sa.Text)
    dedupe_key: Mapped[Optional[str]] = mapped_column(sa.Text)
    created_at: Mapped[datetime] = _ts()
    read_at: Mapped[Optional[datetime]] = _ts(nullable=True)


class MarketIndicatorObservation(Base):
    __tablename__ = "market_indicator_observations"
    id: Mapped[int] = mapped_column(sa.BigInteger().with_variant(sa.Integer, "sqlite"), primary_key=True, autoincrement=True)
    country_code: Mapped[str] = mapped_column(sa.String(2), nullable=False)
    indicator_key: Mapped[str] = mapped_column(sa.Text, nullable=False)
    source: Mapped[str] = mapped_column(sa.Text, nullable=False)
    source_indicator_id: Mapped[str] = mapped_column(sa.Text, nullable=False)
    period: Mapped[str] = mapped_column(sa.Text, nullable=False)
    value: Mapped[Optional[float]] = mapped_column(sa.Numeric)
    unit: Mapped[Optional[str]] = mapped_column(sa.Text)
    data_status: Mapped[str] = mapped_column(sa.Text, nullable=False)
    source_last_updated: Mapped[Optional[datetime]] = mapped_column(sa.Date)
    retrieved_at: Mapped[datetime] = _ts()

    __table_args__ = (sa.UniqueConstraint("country_code", "indicator_key", "source", "period"),)


class RegulatorySource(Base):
    __tablename__ = "regulatory_sources"
    id: Mapped[uuid.UUID] = _uuid_pk()
    country_code: Mapped[str] = mapped_column(sa.String(2), nullable=False)
    authority: Mapped[str] = mapped_column(sa.Text, nullable=False)
    title: Mapped[str] = mapped_column(sa.Text, nullable=False)
    url: Mapped[str] = mapped_column(sa.Text, nullable=False, unique=True)
    category: Mapped[str] = mapped_column(sa.Text, nullable=False)
    active: Mapped[bool] = mapped_column(sa.Boolean, default=True, nullable=False)
    check_interval_hours: Mapped[int] = mapped_column(sa.Integer, default=24, nullable=False)
    last_checked_at: Mapped[Optional[datetime]] = _ts(nullable=True)
    last_status: Mapped[Optional[str]] = mapped_column(sa.Text)
    last_content_hash: Mapped[Optional[str]] = mapped_column(sa.Text)
    created_at: Mapped[datetime] = _ts()


class RegulatoryDocumentVersion(Base):
    __tablename__ = "regulatory_document_versions"
    id: Mapped[uuid.UUID] = _uuid_pk()
    source_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True), sa.ForeignKey("regulatory_sources.id", ondelete="CASCADE"), nullable=False
    )
    content_hash: Mapped[str] = mapped_column(sa.Text, nullable=False)
    content_text: Mapped[str] = mapped_column(sa.Text, nullable=False)
    http_status: Mapped[Optional[int]] = mapped_column(sa.Integer)
    byte_size: Mapped[Optional[int]] = mapped_column(sa.Integer)
    fetched_at: Mapped[datetime] = _ts()

    __table_args__ = (sa.UniqueConstraint("source_id", "content_hash"),)


class RegulatoryChange(Base):
    __tablename__ = "regulatory_changes"
    id: Mapped[uuid.UUID] = _uuid_pk()
    source_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True), sa.ForeignKey("regulatory_sources.id", ondelete="CASCADE"), nullable=False
    )
    previous_version_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        sa.Uuid(as_uuid=True), sa.ForeignKey("regulatory_document_versions.id", ondelete="SET NULL")
    )
    new_version_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True), sa.ForeignKey("regulatory_document_versions.id", ondelete="CASCADE"), nullable=False
    )
    detected_at: Mapped[datetime] = _ts()
    added_lines: Mapped[int] = mapped_column(sa.Integer, default=0, nullable=False)
    removed_lines: Mapped[int] = mapped_column(sa.Integer, default=0, nullable=False)
    diff_excerpt: Mapped[Optional[str]] = mapped_column(sa.Text)
    ai_summary: Mapped[Optional[str]] = mapped_column(sa.Text)
    ai_model: Mapped[Optional[str]] = mapped_column(sa.Text)
    review_status: Mapped[str] = mapped_column(sa.Text, default="unreviewed", nullable=False)
    reviewed_by: Mapped[Optional[uuid.UUID]] = mapped_column(sa.Uuid(as_uuid=True))
    reviewed_at: Mapped[Optional[datetime]] = _ts(nullable=True)


class UploadedDocument(Base):
    __tablename__ = "uploaded_documents"
    id: Mapped[uuid.UUID] = _uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    plan_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        sa.Uuid(as_uuid=True), sa.ForeignKey("expansion_plans.id", ondelete="SET NULL")
    )
    uploaded_by: Mapped[Optional[uuid.UUID]] = mapped_column(sa.Uuid(as_uuid=True))
    filename: Mapped[str] = mapped_column(sa.Text, nullable=False)
    content_type: Mapped[str] = mapped_column(sa.Text, nullable=False)
    byte_size: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(sa.Text, nullable=False)
    storage_path: Mapped[str] = mapped_column(sa.Text, nullable=False)
    status: Mapped[str] = mapped_column(sa.Text, default="uploaded", nullable=False)
    extraction_method: Mapped[Optional[str]] = mapped_column(sa.Text)
    page_count: Mapped[Optional[int]] = mapped_column(sa.Integer)
    extracted_text: Mapped[Optional[str]] = mapped_column(sa.Text)
    extraction: Mapped[Dict[str, Any]] = mapped_column(sa.JSON, default=dict, nullable=False)
    error: Mapped[Optional[str]] = mapped_column(sa.Text)
    reviewed_by: Mapped[Optional[uuid.UUID]] = mapped_column(sa.Uuid(as_uuid=True))
    reviewed_at: Mapped[Optional[datetime]] = _ts(nullable=True)
    created_at: Mapped[datetime] = _ts()


class SimulationRun(Base):
    __tablename__ = "simulation_runs"
    id: Mapped[uuid.UUID] = _uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    plan_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True), sa.ForeignKey("expansion_plans.id", ondelete="CASCADE"), nullable=False
    )
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(sa.Uuid(as_uuid=True))
    country_code: Mapped[str] = mapped_column(sa.String(2), nullable=False)
    seed: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    iterations: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    assumptions: Mapped[Dict[str, Any]] = mapped_column(sa.JSON, nullable=False)
    results: Mapped[Dict[str, Any]] = mapped_column(sa.JSON, nullable=False)
    created_at: Mapped[datetime] = _ts()


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"
    id: Mapped[uuid.UUID] = _uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    plan_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True), sa.ForeignKey("expansion_plans.id", ondelete="CASCADE"), nullable=False
    )
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(sa.Uuid(as_uuid=True))
    country_code: Mapped[str] = mapped_column(sa.String(2), nullable=False)
    method_version: Mapped[str] = mapped_column(sa.Text, nullable=False)
    results: Mapped[Dict[str, Any]] = mapped_column(sa.JSON, nullable=False)
    created_at: Mapped[datetime] = _ts()


class Report(Base):
    __tablename__ = "reports"
    id: Mapped[uuid.UUID] = _uuid_pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    plan_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True), sa.ForeignKey("expansion_plans.id", ondelete="CASCADE"), nullable=False
    )
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(sa.Uuid(as_uuid=True))
    format: Mapped[str] = mapped_column(sa.Text, nullable=False)
    filename: Mapped[str] = mapped_column(sa.Text, nullable=False)
    byte_size: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(sa.Text, nullable=False)
    storage_path: Mapped[str] = mapped_column(sa.Text, nullable=False)
    parameters: Mapped[Dict[str, Any]] = mapped_column(sa.JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = _ts()
