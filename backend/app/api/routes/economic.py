"""
FastAPI routes for Country Economic Indicators and Benchmarking (World Bank Data).
"""

from typing import List
from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.economic import CountryEconomicProfile, EconomicComparisonResponse
from app.services.economic_service import EconomicService

router = APIRouter(prefix="/economic", tags=["Economic Indicators"])


@router.get(
    "/indicators",
    response_model=CountryEconomicProfile,
    summary="Get World Bank economic indicators for a country",
    description="Retrieve latest reported macroeconomic data (GDP, GDP per Capita, Population, Inflation) from the World Bank API.",
)
async def get_country_indicators(
    country: str = Query(..., min_length=2, description="ISO-2 or ISO-3 country code (e.g. 'SG', 'AE', 'DE')")
):
    try:
        return await EconomicService.get_country_indicators(country)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to retrieve World Bank indicators: {str(exc)}",
        )


@router.get(
    "/compare",
    response_model=EconomicComparisonResponse,
    summary="Compare economic indicators across multiple countries",
    description="Retrieve side-by-side World Bank macroeconomic indicators for candidate expansion destinations.",
)
async def compare_countries(
    countries: str = Query("SG,AE,DE", description="Comma-separated country codes (e.g. 'SG,AE,DE')")
):
    try:
        codes = [c.strip().upper() for c in countries.split(",") if c.strip()]
        if not codes:
            codes = ["SG", "AE", "DE"]
        return await EconomicService.compare_countries(codes)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to compare country indicators: {str(exc)}",
        )
