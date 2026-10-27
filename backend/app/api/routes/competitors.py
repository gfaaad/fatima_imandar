"""
FastAPI route for Competitor and Business Ecosystem Search.
Supports Google Places API (New) and OpenStreetMap Overpass API.
"""

from typing import Optional
from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.competitor import CompetitorSearchResponse
from app.services.competitor_service import CompetitorService
from app.services.places_service import MissingApiKeyError, PlacesQuotaExceededError, GooglePlacesError
from app.services.osm_service import OverpassError, OverpassRateLimitError

router = APIRouter(prefix="/competitors", tags=["Competitor Intelligence"])


@router.get(
    "/search",
    response_model=CompetitorSearchResponse,
    summary="Search real-world competitor businesses and ecosystem entities",
    description="Query real-world businesses in a target country/city using Google Places (New) or OpenStreetMap Overpass.",
)
async def search_competitors(
    country: str = Query(..., min_length=2, description="Target country code or name (e.g. 'SG', 'Singapore', 'DE')"),
    city: Optional[str] = Query(None, description="Target city (e.g. 'Singapore', 'Dubai', 'Munich')"),
    industry: Optional[str] = Query("Software", description="Industry or sector (e.g. 'Software', 'Fintech', 'Logistics')"),
    provider: str = Query(
        "osm",
        description="Data provider to query: 'osm' (OpenStreetMap Overpass - free) or 'google' (Google Places New)"
    ),
    radius: Optional[int] = Query(15000, ge=1000, le=50000, description="Search radius in meters (1000 to 50000)"),
    lat: Optional[float] = Query(None, description="Optional latitude coordinate override"),
    lng: Optional[float] = Query(None, description="Optional longitude coordinate override"),
    limit: int = Query(25, ge=1, le=50, description="Maximum number of results to return (1 to 50)"),
):
    try:
        return await CompetitorService.search(
            country=country,
            city=city,
            industry=industry,
            provider=provider,
            radius_meters=radius,
            lat=lat,
            lng=lng,
            limit=limit,
        )
    except MissingApiKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except PlacesQuotaExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        )
    except OverpassRateLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        )
    except (GooglePlacesError, OverpassError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An unexpected error occurred while searching competitors: {str(exc)}",
        )
