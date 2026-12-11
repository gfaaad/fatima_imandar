"""
Competitor Intelligence Service.
Coordinates between Google Places API and OpenStreetMap Overpass API,
handles geographic resolution, distance calculation, deduplication, and result normalization.
"""

import math
import time
import logging
from typing import Dict, List, Optional, Tuple

from app.schemas.competitor import CompetitorItem, CompetitorSearchResponse
from app.services.places_service import PlacesService, MissingApiKeyError, PlacesQuotaExceededError, GooglePlacesError
from app.services.osm_service import OsmService, OverpassError, OverpassRateLimitError
from app.services.geo_analytics import compute_competitor_analytics

logger = logging.getLogger("argus.competitor_service")

# Standard geographical centers for primary target countries and cities
COUNTRY_GEOGRAPHY: Dict[str, Dict] = {
    "SG": {
        "country": "Singapore",
        "default_city": "Singapore",
        "lat": 1.2838,
        "lng": 103.8591,
    },
    "AE": {
        "country": "United Arab Emirates",
        "default_city": "Dubai",
        "lat": 25.2048,
        "lng": 55.2708,
    },
    "DE": {
        "country": "Germany",
        "default_city": "Munich",
        "lat": 48.1351,
        "lng": 11.5820,
    },
    "IN": {
        "country": "India",
        "default_city": "Bengaluru",
        "lat": 12.9716,
        "lng": 77.5946,
    },
    "GB": {
        "country": "United Kingdom",
        "default_city": "London",
        "lat": 51.5074,
        "lng": -0.1278,
    },
    "US": {
        "country": "United States",
        "default_city": "San Francisco",
        "lat": 37.7749,
        "lng": -122.4194,
    },
}

# Known major cities coordinates lookup
CITY_GEOGRAPHY: Dict[str, Tuple[float, float]] = {
    "singapore": (1.2838, 103.8591),
    "dubai": (25.2048, 55.2708),
    "abu dhabi": (24.4539, 54.3773),
    "munich": (48.1351, 11.5820),
    "berlin": (52.5200, 13.4050),
    "frankfurt": (50.1109, 8.6821),
    "hamburg": (53.5511, 9.9937),
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "london": (51.5074, -0.1278),
    "paris": (48.8566, 2.3522),
    "amsterdam": (52.3676, 4.9041),
}


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate the great-circle distance between two points on Earth in km."""
    R = 6371.0  # Earth's radius in kilometers
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2.0) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(R * c, 2)


class CompetitorService:

    @classmethod
    def resolve_geography(
        cls,
        country_input: str,
        city_input: Optional[str] = None,
        lat_input: Optional[float] = None,
        lng_input: Optional[float] = None,
    ) -> Tuple[str, str, float, float]:
        """
        Normalize country name, city name, and central reference coordinates.
        Returns (country_name, city_name, lat, lng).
        """
        raw_code = country_input.strip().upper()
        country_meta = COUNTRY_GEOGRAPHY.get(raw_code)

        if not country_meta:
            # Check by country name
            for code, meta in COUNTRY_GEOGRAPHY.items():
                if meta["country"].lower() == country_input.strip().lower():
                    country_meta = meta
                    break

        country_name = country_meta["country"] if country_meta else country_input.strip()
        city_name = (city_input or "").strip()
        if not city_name:
            city_name = country_meta["default_city"] if country_meta else country_name

        # Determine coordinates
        if lat_input is not None and lng_input is not None:
            lat, lng = lat_input, lng_input
        elif city_name.lower() in CITY_GEOGRAPHY:
            lat, lng = CITY_GEOGRAPHY[city_name.lower()]
        elif country_meta:
            lat, lng = country_meta["lat"], country_meta["lng"]
        else:
            # Default to Singapore if completely unrecognized
            lat, lng = 1.2838, 103.8591

        return country_name, city_name, lat, lng

    @classmethod
    async def search(
        cls,
        country: str,
        city: Optional[str] = None,
        industry: Optional[str] = None,
        provider: str = "osm",
        radius_meters: Optional[int] = 15000,
        lat: Optional[float] = None,
        lng: Optional[float] = None,
        limit: int = 25,
    ) -> CompetitorSearchResponse:
        """
        Search for real-world competitor businesses using either Google Places or OpenStreetMap.
        """
        resolved_country, resolved_city, center_lat, center_lng = cls.resolve_geography(
            country, city, lat, lng
        )
        resolved_industry = (industry or "Software").strip()
        search_radius = radius_meters or 15000
        chosen_provider = provider.strip().lower()

        retrieval_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        # Route to provider
        if chosen_provider in ("google", "google_places", "places"):
            items, was_cached = await PlacesService.search_competitors(
                country=resolved_country,
                city=resolved_city,
                industry=resolved_industry,
                lat=center_lat,
                lng=center_lng,
                radius_meters=search_radius,
                limit=limit,
            )
            notice_text = (
                f"Results ({len(items)}) retrieved from Google Places API (New) Text Search for matching entities in "
                f"{resolved_city}, {resolved_country}. Note: Returned results represent sample matching businesses "
                f"indexed by Google Places and do not indicate the exhaustive totality or total market share of companies in this region."
            )
            provider_label = "Google Places"
            effective_radius = min(int(search_radius), 50000)
        else:
            # OpenStreetMap Overpass API
            items, was_cached = await OsmService.search_competitors(
                country=resolved_country,
                city=resolved_city,
                industry=resolved_industry,
                lat=center_lat,
                lng=center_lng,
                radius_meters=search_radius,
                limit=limit,
            )
            provider_label = items[0].provider if items else "OpenStreetMap Overpass"
            if provider_label.startswith("OpenStreetMap via Photon"):
                notice_text = (
                    f"Public Overpass servers were unavailable, so these {len(items)} results come from a Photon text search "
                    f"of OpenStreetMap offices and coworking spaces in {resolved_city}, {resolved_country}. This covers fewer "
                    f"businesses than a full Overpass query; density metrics are a lower bound. Data: OpenStreetMap (ODbL)."
                )
            else:
                notice_text = (
                    f"Results ({len(items)}) retrieved from OpenStreetMap Overpass API for registered offices in "
                    f"{resolved_city}, {resolved_country}. OpenStreetMap data is licensed under the Open Database License (ODbL). "
                    f"Coverage reflects community-mapped businesses and does not represent total market census."
                )
            effective_radius = OsmService.effective_radius(search_radius)
            if was_cached and items:
                notice_text += f" Cached result retrieved {items[0].retrieved_at}."

        # Calculate distances from search center and deduplicate
        seen_names = set()
        deduped_items: List[CompetitorItem] = []

        for item in items:
            dist = haversine_distance_km(center_lat, center_lng, item.latitude, item.longitude)
            item.distance_km = dist

            norm_name = item.name.strip().lower()
            if norm_name in seen_names:
                continue
            seen_names.add(norm_name)
            deduped_items.append(item)

        # Sort by distance from center
        deduped_items.sort(key=lambda x: x.distance_km or 0.0)

        return CompetitorSearchResponse(
            results=deduped_items,
            total_found=len(deduped_items),
            search_area=f"{resolved_city}, {resolved_country}",
            industry=resolved_industry,
            provider=provider_label,
            retrieved_at=retrieval_iso,
            cached=was_cached,
            notice=notice_text,
            search_center={"lat": center_lat, "lng": center_lng},
            requested_radius_m=int(search_radius),
            effective_radius_m=int(effective_radius),
            analytics=compute_competitor_analytics(deduped_items, center_lat, center_lng, effective_radius, result_limit=limit),
        )
