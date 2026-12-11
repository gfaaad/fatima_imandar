"""
SQLAlchemy ORM model for public.companies.
Accurately maps to the existing Supabase PostgreSQL table definition.
"""

from datetime import datetime, timezone
import uuid
from typing import List, Optional
import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


class Company(Base):
    """
    SQLAlchemy model mapping to public.companies in Supabase.
    Columns:
      id: uuid
      name: text
      headquarters_country: text
      industry: text
      business_scale: text (nullable)
      expansion_objective: text (nullable)
      created_at: timestamp with time zone
      updated_at: timestamp with time zone
    """
    __tablename__ = "companies"

    id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(
        sa.Text,
        nullable=False,
        index=True,
    )
    headquarters_country: Mapped[str] = mapped_column(
        sa.Text,
        nullable=False,
    )
    industry: Mapped[str] = mapped_column(
        sa.Text,
        nullable=False,
    )
    business_scale: Mapped[Optional[str]] = mapped_column(
        sa.Text,
        nullable=True,
        default="11-50 employees",
    )
    expansion_objective: Mapped[Optional[str]] = mapped_column(
        sa.Text,
        nullable=True,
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

    # Added by migration 0002_platform
    workspace_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        sa.Uuid(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True, index=True
    )
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(sa.Uuid(as_uuid=True), nullable=True)
    business_model: Mapped[Optional[str]] = mapped_column(sa.Text, nullable=True)
    annual_revenue_usd: Mapped[Optional[float]] = mapped_column(sa.Numeric(16, 2), nullable=True)
    employee_count: Mapped[Optional[int]] = mapped_column(sa.Integer, nullable=True)
    website: Mapped[Optional[str]] = mapped_column(sa.Text, nullable=True)

    # Relationships
    plans: Mapped[List["ExpansionPlan"]] = relationship(
        "ExpansionPlan",
        back_populates="company",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    # Backward-compatible property alias for current_country
    @property
    def current_country(self) -> str:
        return self.headquarters_country

    @current_country.setter
    def current_country(self, val: str) -> None:
        self.headquarters_country = val

    @property
    def company_size(self) -> Optional[str]:
        return self.business_scale

    @company_size.setter
    def company_size(self, val: Optional[str]) -> None:
        self.business_scale = val

    def __repr__(self) -> str:
        return f"<Company id={self.id} name='{self.name}' hq='{self.headquarters_country}'>"
