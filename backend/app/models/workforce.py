"""
SQLAlchemy ORM model for public.workforce_requirements.
Accurately maps to the existing Supabase PostgreSQL table definition.
"""

from datetime import datetime, timezone
import uuid
from typing import Any, Dict, Optional
import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


class WorkforceRequirement(Base):
    """
    SQLAlchemy model mapping to public.workforce_requirements in Supabase.
    Columns:
      id: uuid
      plan_id: uuid (FK to expansion_plans.id)
      role_category: text
      headcount: integer (default 1)
      experience_level: text (nullable)
      hiring_preference: text (nullable)
      work_mode: text (nullable)
      expected_monthly_salary: numeric (nullable)
      currency: character (default 'INR')
      created_at: timestamp with time zone
    """
    __tablename__ = "workforce_requirements"

    id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    plan_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("expansion_plans.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role_category: Mapped[str] = mapped_column(
        sa.Text,
        nullable=False,
    )
    headcount: Mapped[int] = mapped_column(
        sa.Integer,
        default=1,
        nullable=False,
    )
    experience_level: Mapped[Optional[str]] = mapped_column(
        sa.Text,
        nullable=True,
        default="Mid",
    )
    hiring_preference: Mapped[Optional[str]] = mapped_column(
        sa.Text,
        nullable=True,
        default="Local employee",
    )
    work_mode: Mapped[Optional[str]] = mapped_column(
        sa.Text,
        nullable=True,
        default="On-site",
    )
    expected_monthly_salary: Mapped[Optional[float]] = mapped_column(
        sa.Numeric(12, 2),
        nullable=True,
        default=0.0,
    )
    currency: Mapped[str] = mapped_column(
        sa.String(10),
        default="INR",
        nullable=False,
    )
    # Added by migration 0002_platform: languages, qualification, skill level, etc.
    details: Mapped[Dict[str, Any]] = mapped_column(sa.JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    plan: Mapped["ExpansionPlan"] = relationship(
        "ExpansionPlan",
        back_populates="workforce",
    )

    # Aliases for compatibility
    @property
    def role(self) -> str:
        return self.role_category

    @role.setter
    def role(self, val: str) -> None:
        self.role_category = val

    @property
    def count(self) -> int:
        return self.headcount

    @count.setter
    def count(self, val: int) -> None:
        self.headcount = val

    @property
    def experience(self) -> Optional[str]:
        return self.experience_level

    @experience.setter
    def experience(self, val: Optional[str]) -> None:
        self.experience_level = val

    @property
    def preference(self) -> Optional[str]:
        return self.hiring_preference

    @preference.setter
    def preference(self, val: Optional[str]) -> None:
        self.hiring_preference = val

    @property
    def salary_expectation_monthly_usd(self) -> Optional[float]:
        return float(self.expected_monthly_salary) if self.expected_monthly_salary is not None else 0.0

    @salary_expectation_monthly_usd.setter
    def salary_expectation_monthly_usd(self, val: Optional[float]) -> None:
        self.expected_monthly_salary = val

    def __repr__(self) -> str:
        return f"<WorkforceRequirement id={self.id} role='{self.role_category}' count={self.headcount}>"
