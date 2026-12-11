"""
Pydantic schemas for health monitoring endpoints.
"""

from typing import Optional
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """
    General application health status.
    """
    status: str = Field(default="healthy", description="Application status")
    service: str = Field(default="ARGUS AI Business Expansion Backend", description="Service name")
    version: str = Field(default="1.0.0", description="API version")


class DatabaseHealthResponse(BaseModel):
    """
    Database connection status.
    """
    status: str = Field(..., description="Health status ('healthy' or 'unhealthy')")
    database: str = Field(..., description="Database state ('connected', 'disconnected', 'not_configured')")
    detail: Optional[str] = Field(default=None, description="Safe status message")
    schema_version: Optional[str] = Field(default=None, description="Recorded migration (alembic_version)")
    required_schema_version: Optional[str] = Field(default=None, description="Migration this API version needs")
    schema_current: Optional[bool] = Field(default=None, description="True when the schema matches")
