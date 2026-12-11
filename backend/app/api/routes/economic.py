"""
FastAPI routes for country economic, governance and industry indicators (World Bank WDI + WGI).
"""

from typing import Optional

from fastapi import APIRouter, Query

from app.core.errors import AppError
from app.schemas.economic import CountryEconomicProfile, EconomicComparisonResponse
from app.services.economic_service import (
    COUNTRY_ISO_MAP,
    INDICATOR_DEFINITIONS,
    EconomicService,
    indicators_for_industry,
)

router = APIRouter(prefix="/economic", tags=["Economic Indicators"])

_COUNTRY_PATTERN = r"^[A-Za-z]{2,3}$"


def _keys(industry: Optional[str]):
    return indicators_for_industry(industry) if industry else None


@router.get(
    "/indicators",
    response_model=CountryEconomicProfile,
    summary="Get World Bank indicators for a country",
    description=(
        "Latest reported macro, trade, governance and (optionally) industry-specific indicators. "
        "Each value carries its observation year, unit, source and provider update date. "
        "Unavailable indicators are returned with value null and data_status 'unavailable'."
    ),
)
async def get_country_indicators(
    country: str = Query(..., pattern=_COUNTRY_PATTERN, description="ISO-2 or ISO-3 code, e.g. 'SG'"),
    industry: Optional[str] = Query(None, max_length=80, description="Limit to indicators relevant to this industry"),
):
    return await EconomicService.get_country_indicators(country, _keys(industry))


@router.get(
    "/compare",
    response_model=EconomicComparisonResponse,
    summary="Compare indicators across countries",
)
async def compare_countries(
    countries: str = Query("SG,AE,DE", max_length=60, description="Comma-separated ISO codes"),
    industry: Optional[str] = Query(None, max_length=80),
):
    codes = [c.strip().upper() for c in countries.split(",") if c.strip()][:6] or ["SG", "AE", "DE"]
    bad = [c for c in codes if not (2 <= len(c) <= 3 and c.isalpha())]
    if bad:
        raise AppError(f"Invalid country code(s): {', '.join(bad)}", 400, "invalid_country")
    return await EconomicService.compare_countries(codes, _keys(industry))


@router.get("/catalog", summary="List available indicators and their sources")
def indicator_catalog():
    return {
        "countries": sorted({v["iso2"] for v in COUNTRY_ISO_MAP.values()}),
        "indicators": [
            {"key": k, "id": d["id"], "name": d["name"], "unit": d.get("unit"), "category": d.get("category"),
             "industries": d.get("industries", ["*"])}
            for k, d in INDICATOR_DEFINITIONS.items()
        ],
    }
