"""
Pydantic schemas for competitor business intelligence data.
Normalized across Google Places API (New) and OpenStreetMap Overpass API.
"""

from typing import List, Optional
from pydantic import BaseModel, Field


class CompetitorItem(BaseModel):
    name: str = Field(..., description="Business or entity name")
    address: str = Field(..., description="Formatted or structured address")
    latitude: float = Field(..., description="Geographic latitude coordinate")
    longitude: float = Field(..., description="Geographic longitude coordinate")
    category: str = Field(..., description="Primary business category or office type")
    website_url: Optional[str] = Field(None, description="Official website URL if available")
    map_url: Optional[str] = Field(None, description="Web link to provider listing or map view")
    provider: str = Field(..., description="Data source provider: 'Google Places' or 'OpenStreetMap Overpass'")
    retrieved_at: str = Field(..., description="ISO 8601 UTC timestamp of retrieval")
    place_id: Optional[str] = Field(None, description="Provider entity ID")
    distance_km: Optional[float] = Field(None, description="Distance from central hub/search point in km")


class CompetitorSearchResponse(BaseModel):
    results: List[CompetitorItem] = Field(default_factory=list, description="List of normalized matching entities")
    total_found: int = Field(..., description="Number of results returned by provider")
    search_area: str = Field(..., description="Geographic query area (e.g. 'Singapore, Singapore')")
    industry: str = Field(..., description="Industry or sector queried")
    provider: str = Field(..., description="Provider used for this search ('google' or 'osm')")
    retrieved_at: str = Field(..., description="ISO 8601 UTC timestamp of retrieval")
    cached: bool = Field(False, description="Whether response was served from cache")
    notice: str = Field(
        ...,
        description="Transparency note on data scope, provider terms, and non-exhaustive coverage"
    )
