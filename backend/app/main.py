"""
ARGUS AI Business Expansion Advisor - FastAPI Main Application.
"""

from contextlib import asynccontextmanager
import asyncio
import logging
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import api_router, health_router
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.core.middleware import RequestContextMiddleware
from app.db.session import get_engine

# Configure logging
logging.basicConfig(
    level=getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO),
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
    from app.core.auth import validate_auth_configuration
    validate_auth_configuration()  # refuses to start in production without auth

    # Warm the embedding model and vector store in the background so the first
    # regulatory question does not pay the ~60 s model-loading cost.
    async def _warm_rag():
        try:
            from app.services.rag_service import warm_up
            await asyncio.to_thread(warm_up)
        except Exception as exc:  # warm-up is best effort
            logger.warning("RAG warm-up skipped: %s", type(exc).__name__)

    warm_task = asyncio.create_task(_warm_rag()) if settings.ENVIRONMENT != "test" else None

    from app.services.scheduler import start_scheduler, stop_scheduler
    start_scheduler()
    yield
    stop_scheduler()
    if warm_task and not warm_task.done():
        warm_task.cancel()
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
# Middleware & error handling
# ------------------------------------------------------------------------------
# Auth uses bearer tokens (Authorization header), not cookies, so credentials are off.
# Any localhost port is accepted only in development.
#
# Order matters: Starlette runs the middleware added LAST as the outermost
# layer. CORS is added last so that every response — including the 429s the
# rate limiter returns itself — carries Access-Control-Allow-Origin. Without
# it the browser hides the real status and the UI reports "unreachable".
app.add_middleware(RequestContextMiddleware, requests_per_minute=settings.RATE_LIMIT_PER_MINUTE)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_origin_regex=(r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"
                        if settings.ENVIRONMENT == "development" else None),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    # X-Workspace-ID is sent by the frontend on every authenticated request;
    # leaving it out made the browser reject the preflight (HTTP 400), which the
    # app surfaced as "Backend server unreachable".
    allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-Workspace-ID"],
    expose_headers=["X-Request-ID", "Content-Disposition"],
)
register_exception_handlers(app)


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
