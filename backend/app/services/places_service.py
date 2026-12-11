"""
Google Places API (New) Service.
Integrates with Google Places Text Search (New) and Nearby Search (New) using official field masks.
"""

import time
import logging
from typing import Dict, List, Optional, Tuple
import httpx

from app.core.config import settings
from app.schemas.competitor import CompetitorItem

logger = logging.getLogger("argus.places")

# In-memory TTL cache for Google Places queries
# Key: query_signature -> (timestamp, List[CompetitorItem])
_places_cache: Dict[str, Tuple[float, List[CompetitorItem]]] = {}


class GooglePlacesError(Exception):
    """Base exception for Google Places API errors."""
    pass


class MissingApiKeyError(GooglePlacesError):
    """Raised when Google Places API key is not configured."""
    pass


class PlacesQuotaExceededError(GooglePlacesError):
    """Raised when rate limit or billing quota is exceeded (429/403)."""
    pass


class PlacesService:
    BASE_URL = "https://places.googleapis.com/v1"

    @classmethod
    def is_configured(cls) -> bool:
        key = settings.GOOGLE_PLACES_API_KEY.strip()
        return bool(key and key != "your_google_places_api_key_here")

    @classmethod
    async def search_competitors(
        cls,
        country: str,
        city: str,
        industry: str,
        lat: Optional[float] = None,
        lng: Optional[float] = None,
        radius_meters: Optional[int] = None,
        limit: int = 20,
    ) -> Tuple[List[CompetitorItem], bool]:
        """
        Execute a Text Search (New) request to Google Places API.
        Returns (results, was_cached).
        """
        if not cls.is_configured():
            raise MissingApiKeyError(
                "Google Places API key is not configured in backend/.env. "
                "Please configure GOOGLE_PLACES_API_KEY or select OpenStreetMap Overpass ('osm') provider."
            )

        # Check in-memory cache
        cache_key = f"{country.strip().lower()}:{city.strip().lower()}:{industry.strip().lower()}:{lat}:{lng}:{radius_meters}:{limit}"
        now = time.time()
        if cache_key in _places_cache:
            ts, cached_items = _places_cache[cache_key]
            if now - ts < settings.CACHE_TTL_COMPETITORS:
                logger.info(f"Serving Google Places results from cache for {cache_key}")
                return cached_items, True

        query_text = f"{industry} companies in {city}, {country}".strip()
        endpoint = f"{cls.BASE_URL}/places:searchText"

        field_mask = (
            "places.id,"
            "places.displayName,"
            "places.formattedAddress,"
            "places.location,"
            "places.primaryType,"
            "places.primaryTypeDisplayName,"
            "places.websiteUri,"
            "places.googleMapsUri"
        )

        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": settings.GOOGLE_PLACES_API_KEY.strip(),
            "X-Goog-FieldMask": field_mask,
        }

        body: Dict = {
            "textQuery": query_text,
            "pageSize": min(limit, 20),
            "languageCode": "en",
        }

        # If coordinates and radius are available, bias results to that area
        if lat is not None and lng is not None:
            radius = float(radius_meters or 15000)
            body["locationBias"] = {
                "circle": {
                    "center": {"latitude": lat, "longitude": lng},
                    "radius": min(radius, 50000.0),
                }
            }

        retrieval_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        try:
            async with httpx.AsyncClient(timeout=settings.HTTP_TIMEOUT_SECONDS) as client:
                response = await client.post(endpoint, headers=headers, json=body)

            if response.status_code == 429:
                raise PlacesQuotaExceededError("Google Places request limit exceeded (HTTP 429).")
            if response.status_code in (401, 403):
                err_detail = "Invalid or restricted Google Places API key."
                try:
                    err_json = response.json()
                    err_detail = err_json.get("error", {}).get("message", err_detail)
                except Exception:
                    pass
                raise PlacesQuotaExceededError(f"Google Places authorization failed: {err_detail}")
            if response.status_code != 200:
                logger.warning("Google Places returned HTTP %s: %s", response.status_code, response.text[:200])
                raise GooglePlacesError(f"Google Places API returned an error (HTTP {response.status_code}).")

            try:
                data = response.json()
            except ValueError:
                raise GooglePlacesError("Google Places API returned an unreadable response.")
            places_raw = data.get("places", [])

            items: List[CompetitorItem] = []
            for place in places_raw:
                loc = place.get("location", {})
                plat = loc.get("latitude")
                plng = loc.get("longitude")
                if plat is None or plng is None:
                    continue

                display_name = place.get("displayName", {}).get("text", "Unknown Business")
                category_name = (
                    place.get("primaryTypeDisplayName", {}).get("text")
                    or place.get("primaryType")
                    or industry
                )
                category_clean = category_name.replace("_", " ").title()

                items.append(
                    CompetitorItem(
                        name=display_name,
                        address=place.get("formattedAddress", f"{city}, {country}"),
                        latitude=float(plat),
                        longitude=float(plng),
                        category=category_clean,
                        website_url=place.get("websiteUri"),
                        map_url=place.get("googleMapsUri"),
                        provider="Google Places",
                        retrieved_at=retrieval_iso,
                        place_id=place.get("id"),
                    )
                )

            # Store in cache
            _places_cache[cache_key] = (now, items)
            return items, False

        except httpx.TimeoutException:
            raise GooglePlacesError("Google Places API request timed out. Please try again.")
        except httpx.RequestError as exc:
            logger.warning("Google Places network error: %s", exc)
            raise GooglePlacesError("Could not reach Google Places. Please try again.")
