"""
FastAPI route for Competitor and Business Ecosystem Search.
Supports Google Places API (New) and OpenStreetMap Overpass API.
"""

from typing import Optional
from fastapi import APIRouter, Depends, Query, status

from app.core.auth import require_session
from app.core.errors import AppError, UpstreamError

from app.schemas.competitor import CompetitorSearchResponse
from app.services.competitor_service import CompetitorService
from app.services.places_service import MissingApiKeyError, PlacesQuotaExceededError, GooglePlacesError
from app.services.osm_service import CityNotFoundError, OverpassError, OverpassRateLimitError

router = APIRouter(prefix="/competitors", tags=["Competitor Intelligence"])


@router.get(
    "/search",
    response_model=CompetitorSearchResponse,
    dependencies=[Depends(require_session)],  # spends provider quota
    summary="Search real-world competitor businesses and ecosystem entities",
    description="Query real-world businesses in a target country/city using Google Places (New) or OpenStreetMap Overpass.",
)
async def search_competitors(
    country: str = Query(..., min_length=2, max_length=60, description="Target country code or name (e.g. 'SG', 'Singapore', 'DE')"),
    city: Optional[str] = Query(None, max_length=100, description="Target city (e.g. 'Singapore', 'Dubai', 'Munich')"),
    industry: Optional[str] = Query("Software", max_length=100, description="Industry or sector (e.g. 'Software', 'Fintech', 'Logistics')"),
    provider: str = Query(
        "osm",
        description="Data provider to query: 'osm' (OpenStreetMap Overpass - free) or 'google' (Google Places New)"
    ),
    radius: Optional[int] = Query(15000, ge=1000, le=50000, description="Search radius in meters (1000 to 50000)"),
    lat: Optional[float] = Query(None, ge=-90, le=90, description="Optional latitude coordinate override"),
    lng: Optional[float] = Query(None, ge=-180, le=180, description="Optional longitude coordinate override"),
    limit: int = Query(25, ge=1, le=50, description="Maximum number of results to return (1 to 50)"),
):
    if (lat is None) != (lng is None):
        raise AppError("Provide both lat and lng, or neither.", 422, "invalid_coordinates")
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
    except CityNotFoundError as exc:
        raise AppError(str(exc), status.HTTP_404_NOT_FOUND, "place_not_found")
    except MissingApiKeyError as exc:
        raise AppError(str(exc), status.HTTP_400_BAD_REQUEST, "provider_not_configured")
    except (PlacesQuotaExceededError, OverpassRateLimitError) as exc:
        raise AppError(str(exc), status.HTTP_429_TOO_MANY_REQUESTS, "provider_rate_limited")
    except (GooglePlacesError, OverpassError) as exc:
        # Messages raised by these services are written for end users (no internals).
        raise UpstreamError(str(exc))
