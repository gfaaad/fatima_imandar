"""
Counts of the work saved against a plan, used by the guided workflow to derive
which steps are complete. Nothing here is user-editable; it is read from the
tables that the documents, risk, simulation and report features write to.
"""

from typing import Optional
from datetime import datetime
from pydantic import BaseModel


class PlanProgressResponse(BaseModel):
    plan_id: str
    workforce_roles: int
    documents_uploaded: int
    documents_reviewed: int
    risk_assessments: int
    simulation_runs: int
    reports: int
    last_activity_at: Optional[datetime] = None
