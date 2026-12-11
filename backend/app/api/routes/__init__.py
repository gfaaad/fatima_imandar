"""
API v1 Router aggregation.
"""

from fastapi import APIRouter
from app.api.routes.health import router as health_router
from app.api.routes.companies import router as companies_router
from app.api.routes.plans import router as plans_router
from app.api.routes.workforce import router as workforce_router
from app.api.routes.competitors import router as competitors_router
from app.api.routes.economic import router as economic_router
from app.api.routes.fx import router as fx_router
from app.api.routes.ml import router as ml_router
from app.api.routes.regulatory import router as regulatory_router
from app.api.routes.account import router as account_router
from app.api.routes.analytics import router as analytics_router
from app.api.routes.reports import router as reports_router
from app.api.routes.documents import router as documents_router

api_router = APIRouter()

# Mount existing entities and real-world data providers
api_router.include_router(companies_router)
api_router.include_router(plans_router)
api_router.include_router(workforce_router)
api_router.include_router(competitors_router)
api_router.include_router(economic_router)
api_router.include_router(fx_router)
api_router.include_router(ml_router)
api_router.include_router(regulatory_router)
api_router.include_router(account_router)
api_router.include_router(analytics_router)
api_router.include_router(reports_router)
api_router.include_router(documents_router)

__all__ = ["api_router", "health_router"]

