"""
ARGUS AI Business Expansion Advisor - FastAPI Main Application.
"""

from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from app.api.routes import api_router, health_router
from app.core.config import settings
from app.db.session import get_engine

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("argus.backend")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application startup and shutdown lifespan handler.
    """
    logger.info("Starting %s v%s...", settings.PROJECT_NAME, settings.VERSION)
    logger.info("Allowed CORS Origins: %s", settings.ALLOWED_ORIGINS)
    if settings.is_database_configured:
        logger.info("Database URL configured: %s", settings.sanitized_database_url())
        get_engine()
    else:
        logger.warning(
            "DATABASE_URL is not configured or contains placeholder credentials. "
            "Please configure backend/.env with your Supabase connection string."
        )
    yield
    logger.info("Shutting down %s...", settings.PROJECT_NAME)


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="""
# ARGUS AI Business Expansion Advisor — Backend API

Backend services supporting the ARGUS decision-support platform for startups and SMEs.

### Key Capabilities:
- **Company Profile Persistence**: Multi-attribute startup profiles (domain, model, headcount, domestic currency, revenue).
- **Expansion Plans**: Country-specific expansion strategies with prioritized weights, budget overrides, and checklist states.
- **Workforce Requirements**: Granular 14-role workforce staffing plans with local/foreign preferences and salary budgeting.
- **Health & Diagnostics**: Real-time service and Supabase PostgreSQL connectivity validation.

*Security Note: All database credentials remain strictly on the backend. Never expose connection strings to the frontend.*
    """,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ------------------------------------------------------------------------------
# CORS Middleware Configuration
# ------------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    allow_headers=["*"],
)

# ------------------------------------------------------------------------------
# Safe Global Exception Handlers
# ------------------------------------------------------------------------------
@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
    """
    Safely captures database-level errors without exposing sensitive credentials,
    internal schema names, or stack traces in API responses.
    """
    logger.error("Database error during request %s %s: %s", request.method, request.url.path, type(exc).__name__)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "An internal database error occurred while processing the request. Details have been logged safely."
        },
    )


# ------------------------------------------------------------------------------
# Route Registration
# ------------------------------------------------------------------------------
# Health endpoints at root level: /health and /health/database
app.include_router(health_router)

# Versioned API routes under /api/v1
app.include_router(api_router, prefix=settings.API_V1_STR)
# Mount health also under /api/v1 for convenience
app.include_router(health_router, prefix=settings.API_V1_STR)


@app.get("/", include_in_schema=False)
def root_redirect():
    """
    Root endpoint directing developers to the interactive API documentation.
    """
    return {
        "message": f"Welcome to {settings.PROJECT_NAME}",
        "documentation": "/docs",
        "health": "/health",
        "api_v1": settings.API_V1_STR,
    }
