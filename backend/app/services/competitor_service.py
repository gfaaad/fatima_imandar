"""
Competitor Intelligence Service.
Coordinates between Google Places API and OpenStreetMap Overpass API,
handles geographic resolution, distance calculation, deduplication, and result normalization.
"""

import time
from typing import Dict, List, Optional, Tuple

from app.schemas.competitor import CompetitorItem, CompetitorSearchResponse
from app.services.places_service import PlacesService
from app.services.osm_service import CityNotFoundError, OsmService, geocode_city
from app.services.geo_analytics import compute_competitor_analytics, haversine_km
from app.services.industry_taxonomy import profile_for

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

# Preset city centres. Any other city is looked up by name inside the selected country.
CITY_GEOGRAPHY: Dict[Tuple[str, str], Tuple[float, float]] = {
    ("SG", "singapore"): (1.2838, 103.8591),
    ("AE", "dubai"): (25.2048, 55.2708),
    ("AE", "abu dhabi"): (24.4539, 54.3773),
    ("DE", "munich"): (48.1351, 11.5820),
    ("DE", "berlin"): (52.5200, 13.4050),
    ("DE", "frankfurt"): (50.1109, 8.6821),
    ("DE", "hamburg"): (53.5511, 9.9937),
    ("IN", "bengaluru"): (12.9716, 77.5946),
    ("IN", "mumbai"): (19.0760, 72.8777),
    ("GB", "london"): (51.5074, -0.1278),
    ("US", "san francisco"): (37.7749, -122.4194),
}


class CompetitorService:

    @classmethod
    async def resolve_geography(
        cls,
        country_input: str,
        city_input: Optional[str] = None,
        lat_input: Optional[float] = None,
        lng_input: Optional[float] = None,
    ) -> Tuple[str, str, float, float]:
        """Returns (country_name, city_name, lat, lng). Unknown places raise CityNotFoundError:
        showing another city's businesses under the requested name would be wrong data."""
        wanted = country_input.strip()
        code = next((c for c, m in COUNTRY_GEOGRAPHY.items()
                     if wanted.upper() == c or wanted.lower() == m["country"].lower()), None)
        if code is None:
            supported = ", ".join(m["country"] for m in COUNTRY_GEOGRAPHY.values())
            raise CityNotFoundError(f"“{wanted[:60]}” is not a supported country. Supported: {supported}.")
        meta = COUNTRY_GEOGRAPHY[code]
        city = (city_input or "").strip() or meta["default_city"]
        if lat_input is not None and lng_input is not None:
            return meta["country"], city, lat_input, lng_input
        if (code, city.lower()) in CITY_GEOGRAPHY:
            return (meta["country"], city, *CITY_GEOGRAPHY[(code, city.lower())])
        name, lat, lng = await geocode_city(code, meta["country"], city)
        return meta["country"], name, lat, lng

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
        """Search real businesses using Google Places or OpenStreetMap."""
        area_country, area_city, center_lat, center_lng = await cls.resolve_geography(country, city, lat, lng)
        industry_label = (industry or "Software").strip()
        search_radius = radius_meters or 15000
        area = f"{area_city}, {area_country}"

        if provider.strip().lower() in ("google", "google_places", "places"):
            found, cached = await PlacesService.search_competitors(
                country=area_country, city=area_city, industry=industry_label,
                lat=center_lat, lng=center_lng, radius_meters=search_radius, limit=limit,
            )
            items: List[CompetitorItem] = []
            seen = set()
            for item in found:
                item.distance_km = round(haversine_km(center_lat, center_lng, item.latitude, item.longitude), 2)
                spot = (item.name.strip().lower(), round(item.latitude, 3), round(item.longitude, 3))
                if spot not in seen:
                    seen.add(spot)
                    items.append(item)
            items.sort(key=lambda x: x.distance_km or 0.0)
            label, stale = "Google Places", False
            effective_radius = min(int(search_radius), 50000)
            # Read the retrieval time from the data so a cached answer keeps its real age.
            retrieved_at = found[0].retrieved_at if found else time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            notice = (f"Top {len(items)} Google Places text-search matches in {area}. This is a sample of businesses "
                      f"indexed by Google, not a market census or a measure of market share.")
            analytics = compute_competitor_analytics(items, center_lat, center_lng, effective_radius,
                                                     truncated=len(found) >= min(limit, 20))
        else:
            result = await OsmService.search_competitors(
                country=area_country, city=area_city, industry=industry_label,
                lat=center_lat, lng=center_lng, radius_meters=search_radius,
            )
            items = result.matched[:limit]
            if len(items) < min(limit, 10):  # few matches: add nearby companies, marked industry_match=False
                items = items + result.context[:min(limit, 25) - len(items)]
            label, cached, stale, retrieved_at = result.source, result.cached, result.stale, result.retrieved_at
            effective_radius = OsmService.effective_radius(search_radius)
            count = len(result.matched)
            notice = f"{count} {'business' if count == 1 else 'businesses'} in {area} matched the industry in OpenStreetMap (ODbL)."
            if stale:
                notice = f"OpenStreetMap services are unavailable. Showing the result saved on {retrieved_at}. " + notice
            elif label.startswith("OpenStreetMap via Photon"):
                notice += (" Overpass servers were unavailable, so Photon supplied the nearest mapped places"
                           + (f" (up to {result.complete_radius_km:.1f} km away)." if result.complete_radius_km else "."))
            notice += " Coverage depends on community mapping, so this is not a market census or a measure of market share."
            note = profile_for(industry_label).note
            if note:
                notice += f" {note}"
            analytics = compute_competitor_analytics(
                result.matched + [i for i in items if i.industry_match is False], center_lat, center_lng,
                effective_radius, truncated=result.truncated, complete_radius_km=result.complete_radius_km)

        return CompetitorSearchResponse(
            results=items,
            total_found=len(items),
            search_area=area,
            industry=industry_label,
            provider=label,
            retrieved_at=retrieved_at,
            cached=cached,
            stale=stale,
            notice=notice,
            search_center={"lat": center_lat, "lng": center_lng},
            requested_radius_m=int(search_radius),
            effective_radius_m=int(effective_radius),
            analytics=analytics,
        )
