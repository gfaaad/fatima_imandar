"""
Health check endpoints for application and database monitoring.
"""

from fastapi import APIRouter, Response, status
from app.core.config import settings
from app.db.schema_guard import EXPECTED_SCHEMA_VERSION, schema_status
from app.db.session import check_database_connection, get_engine
from app.schemas.health import HealthResponse, DatabaseHealthResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Application Health Check",
    description="Returns the operational status and version of the ARGUS Backend service.",
)
def get_health() -> HealthResponse:
    return HealthResponse(
        status="healthy",
        service=settings.PROJECT_NAME,
        version=settings.VERSION,
    )


@router.get(
    "/health/database",
    response_model=DatabaseHealthResponse,
    summary="Database Connectivity Health Check",
    description="Tests live connectivity to the configured Supabase PostgreSQL database.",
)
def get_database_health(response: Response) -> DatabaseHealthResponse:
    if not settings.is_database_configured:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return DatabaseHealthResponse(
            status="unhealthy",
            database="not_configured",
            detail="DATABASE_URL is not set or contains default placeholder credentials.",
        )

    is_healthy, message = check_database_connection()
    if not is_healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return DatabaseHealthResponse(
            status="unhealthy",
            database="disconnected",
            detail=message,
        )

    current, version = schema_status(get_engine())
    if not current:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return DatabaseHealthResponse(
        status="healthy" if current else "migration_pending",
        database="connected",
        detail=message if current else
        "Connected, but the schema is out of date. Apply backend/migrations/sql/0002_platform.sql.",
        schema_version=version,
        required_schema_version=EXPECTED_SCHEMA_VERSION,
        schema_current=current,
    )
