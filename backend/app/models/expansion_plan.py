"""
SQLAlchemy ORM model for public.expansion_plans.
Accurately maps to the existing Supabase PostgreSQL table definition.
"""

from datetime import datetime, timezone
import uuid
from typing import List, Dict, Any, Optional
import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


class ExpansionPlan(Base):
    """
    SQLAlchemy model mapping to public.expansion_plans in Supabase.
    Columns:
      id: uuid
      company_id: uuid (FK to companies.id)
      title: text
      target_country_code: text (nullable)
      budget: numeric (nullable)
      currency: character (default 'INR')
      timeline: text (nullable)
      factor_weights: jsonb (default '{}')
      profile_data: jsonb (default '{}')
      cost_overrides: jsonb (default '{}')
      completed_checklist: jsonb (default '[]')
      created_at: timestamp with time zone
      updated_at: timestamp with time zone
    """
    __tablename__ = "expansion_plans"

    id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(
        sa.Text,
        nullable=False,
    )
    target_country_code: Mapped[Optional[str]] = mapped_column(
        sa.Text,
        nullable=True,  # no default: SQLAlchemy would turn an unchosen country into it
    )
    budget: Mapped[Optional[float]] = mapped_column(
        sa.Numeric(14, 2),
        nullable=True,
    )
    currency: Mapped[str] = mapped_column(
        sa.String(10),
        default="INR",
        nullable=False,
    )
    timeline: Mapped[Optional[str]] = mapped_column(
        sa.Text,
        nullable=True,
        default="3-6 months",
    )
    factor_weights: Mapped[Dict[str, Any]] = mapped_column(
        sa.JSON,
        default=dict,
        nullable=False,
    )
    profile_data: Mapped[Dict[str, Any]] = mapped_column(
        sa.JSON,
        default=dict,
        nullable=False,
    )
    cost_overrides: Mapped[Dict[str, float]] = mapped_column(
        sa.JSON,
        default=dict,
        nullable=False,
    )
    completed_checklist: Mapped[List[str]] = mapped_column(
        sa.JSON,
        default=list,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Added by migration 0002_platform (workspace_id is kept equal to the company's by a DB trigger)
    workspace_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        sa.Uuid(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True, index=True
    )
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(sa.Uuid(as_uuid=True), nullable=True)
    status: Mapped[str] = mapped_column(sa.Text, default="draft", server_default="draft", nullable=False)
    current_step: Mapped[int] = mapped_column(sa.SmallInteger, default=1, server_default="1", nullable=False)
    workflow_state: Mapped[Dict[str, Any]] = mapped_column(sa.JSON, default=dict, nullable=False)
    schema_version: Mapped[int] = mapped_column(sa.SmallInteger, default=2, server_default="2", nullable=False)

    # Relationships
    company: Mapped["Company"] = relationship(
        "Company",
        back_populates="plans",
    )
    workforce: Mapped[List["WorkforceRequirement"]] = relationship(
        "WorkforceRequirement",
        back_populates="plan",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    # Aliases for compatibility
    @property
    def name(self) -> str:
        return self.title

    @name.setter
    def name(self, val: str) -> None:
        self.title = val

    @property
    def completed_checklist_ids(self) -> List[str]:
        return self.completed_checklist

    @completed_checklist_ids.setter
    def completed_checklist_ids(self, val: List[str]) -> None:
        self.completed_checklist = val

    def __repr__(self) -> str:
        return f"<ExpansionPlan id={self.id} title='{self.title}' target='{self.target_country_code}'>"
