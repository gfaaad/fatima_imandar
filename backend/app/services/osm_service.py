"""
OpenStreetMap Overpass API Service.
Retrieves real mapped businesses, corporate offices, and tech centers from OSM.
Adheres strictly to OpenStreetMap Acceptable Use Policy, rate limits, and ODbL attribution.
"""

import math
import time
import logging
from typing import Dict, List, Optional, Tuple
import httpx

from app.core.config import settings
from app.schemas.competitor import CompetitorItem

logger = logging.getLogger("argus.osm")

# In-memory TTL cache for Overpass queries
_osm_cache: Dict[str, Tuple[float, List[CompetitorItem]]] = {}

# Non-commercial office tags to filter out
EXCLUDED_OFFICE_TYPES = {
    "government",
    "diplomatic",
    "embassy",
    "consulate",
    "political_party",
    "ngo",
    "religion",
    "association",
    "charity",
    "administrative",
}

EXCLUDED_NAME_KEYWORDS = (
    "embassy",
    "consulate",
    "ministry of",
    "department of",
    "high commission",
    "police",
    "parliament",
    "prime minister",
    "presidency",
)

# Known Overpass public endpoints for fallback reliability
FALLBACK_ENDPOINTS = [
    "https://lz4.overpass-api.de/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://z.overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]


class OverpassError(Exception):
    """Base exception for OpenStreetMap Overpass API errors."""
    pass


class OverpassRateLimitError(OverpassError):
    """Raised when Overpass rate limit is hit (HTTP 429)."""
    pass


def classify_osm_category(tags: Dict[str, str], requested_industry: str) -> str:
    """Classify OSM tags into a clean business category label."""
    office = tags.get("office", "").lower()
    amenity = tags.get("amenity", "").lower()
    industrial = tags.get("industrial", "").lower()
    craft = tags.get("craft", "").lower()

    if office in ("it", "software", "web_design", "telecommunication") or "software" in office:
        return "IT & Software"
    if office in ("financial", "bank", "insurance", "accountant", "investment", "tax_advisor") or amenity == "bank":
        return "Financial Services"
    if office in ("logistics", "courier", "shipping", "freight"):
        return "Logistics & Supply Chain"
    if industrial in ("manufacturing", "factory", "electronics") or craft in ("electronics", "metal_construction"):
        return "Manufacturing & Industrial"
    if office in ("consulting", "lawyer", "advertising", "marketing"):
        return "Professional Consulting"
    if amenity == "coworking_space" or office == "coworking":
        return "Coworking & Innovation Hub"
    if office in ("company", "corporate", "headquarters"):
        return "Corporate Headquarters"

    return office.replace("_", " ").title() if office else "Mapped Business"


def matches_industry(tags: Dict[str, str], name: str, industry: str) -> bool:
    """Determine whether an OSM element matches the requested industry query."""
    if not industry or industry.lower() in ("all", "all industries", "general"):
        return True

    ind = industry.lower()
    name_lower = name.lower()
    office = tags.get("office", "").lower()
    amenity = tags.get("amenity", "").lower()
    industrial = tags.get("industrial", "").lower()

    # Software / Tech / SaaS / AI / Cyber
    if any(k in ind for k in ("soft", "tech", "saas", "it", "cyber", "ai", "cloud")):
        if office in ("it", "software", "telecommunication", "web_design", "coworking"):
            return True
        if amenity == "coworking_space":
            return True
        if any(t in name_lower for t in ("tech", "software", "cloud", "data", "cyber", "digital", "systems", "solutions", "ai", "labs")):
            return True

    # FinTech / Finance / Banking / Payments / Investment
    if any(k in ind for k in ("fin", "bank", "pay", "invest", "wealth", "insur")):
        if office in ("financial", "bank", "insurance", "accountant", "investment", "tax_advisor"):
            return True
        if amenity == "bank":
            return True
        if any(t in name_lower for t in ("capital", "finance", "bank", "pay", "invest", "fund", "asset", "trading")):
            return True

    # Manufacturing / Industrial / Hardware
    if any(k in ind for k in ("manuf", "indust", "hardware", "factor", "electron")):
        if industrial in ("manufacturing", "factory", "electronics", "warehouse"):
            return True
        if any(t in name_lower for t in ("industr", "manufact", "factory", "precision", "engineer", "semiconductor")):
            return True

    # Logistics / Freight / Transport / E-commerce
    if any(k in ind for k in ("logist", "freight", "transport", "ship", "supply", "e-com")):
        if office in ("logistics", "courier", "shipping", "freight"):
            return True
        if any(t in name_lower for t in ("logistics", "freight", "shipping", "express", "cargo", "transport")):
            return True

    # Default fallback: check if industry keyword appears in office or name
    if ind in office or ind in name_lower:
        return True

    return False


class OsmService:
    USER_AGENT = "ARGUS-AI-Expansion-Advisor/1.0 (https://argus.ai; contact: dev@argus.ai)"

    @classmethod
    async def search_competitors(
        cls,
        country: str,
        city: str,
        industry: str,
        lat: float,
        lng: float,
        radius_meters: int = 5000,
        limit: int = 30,
    ) -> Tuple[List[CompetitorItem], bool]:
        """
        Execute an optimized bounding-box Overpass QL query against public Overpass API.
        Returns (results, was_cached).
        """
        cache_key = f"osm:{country.strip().lower()}:{city.strip().lower()}:{industry.strip().lower()}:{round(lat, 3)}:{round(lng, 3)}:{radius_meters}:{limit}"
        now = time.time()
        if cache_key in _osm_cache:
            ts, cached_items = _osm_cache[cache_key]
            if now - ts < settings.CACHE_TTL_COMPETITORS:
                logger.info(f"Serving OSM results from cache for {cache_key}")
                return cached_items, True

        # Compute bounding box using R-tree indexed spatial queries (sub-2 second execution)
        search_radius = max(1500, min(radius_meters, 8000))
        lat_delta = search_radius / 111320.0
        lng_delta = search_radius / (111320.0 * max(0.1, math.cos(math.radians(lat))))
        s = round(lat - lat_delta, 4)
        w = round(lng - lng_delta, 4)
        n = round(lat + lat_delta, 4)
        e = round(lng + lng_delta, 4)

        overpass_query = f"""[out:json][timeout:15];
(
  node["office"]["name"]({s},{w},{n},{e});
  node["amenity"="coworking_space"]["name"]({s},{w},{n},{e});
  node["industrial"]["name"]({s},{w},{n},{e});
);
out 40;
"""

        headers = {
            "User-Agent": cls.USER_AGENT,
            "Accept": "application/json",
        }

        retrieval_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        # Build list of endpoints to try: primary first, followed by fallbacks
        endpoints_to_try = [settings.OVERPASS_API_URL]
        for ep in FALLBACK_ENDPOINTS:
            if ep not in endpoints_to_try:
                endpoints_to_try.append(ep)

        raw_elements = None
        last_error = None

        for endpoint in endpoints_to_try:
            try:
                async with httpx.AsyncClient(timeout=8.0) as client:
                    response = await client.post(
                        endpoint,
                        data={"data": overpass_query},
                        headers=headers,
                    )

                if response.status_code == 429:
                    raise OverpassRateLimitError(
                        "OpenStreetMap Overpass server is busy (rate limit 429). Please wait a moment before querying."
                    )
                if response.status_code == 200:
                    data = response.json()
                    raw_elements = data.get("elements", [])
                    break
                else:
                    logger.warning(f"Overpass endpoint {endpoint} returned status {response.status_code}")
                    last_error = f"HTTP {response.status_code}"
            except OverpassRateLimitError:
                raise
            except (httpx.TimeoutException, httpx.RequestError) as exc:
                logger.warning(f"Failed to query Overpass endpoint {endpoint}: {exc}")
                last_error = str(exc)

        if raw_elements is None:
            raise OverpassError(
                f"Public OpenStreetMap Overpass servers are currently under load or unavailable: {last_error}. "
                "Please wait a few seconds and retry."
            )

        items: List[CompetitorItem] = []
        fallback_companies: List[CompetitorItem] = []

        for el in raw_elements:
            tags = el.get("tags", {})
            name = tags.get("name") or tags.get("name:en")
            if not name or len(name.strip()) < 2:
                continue

            office_tag = tags.get("office", "").lower()
            name_lower = name.lower()

            # Filter non-commercial entities (embassies, government ministries, etc.)
            if office_tag in EXCLUDED_OFFICE_TYPES:
                continue
            if any(k in name_lower for k in EXCLUDED_NAME_KEYWORDS):
                continue

            el_lat = el.get("lat") or el.get("center", {}).get("lat")
            el_lon = el.get("lon") or el.get("center", {}).get("lon")
            if el_lat is None or el_lon is None:
                continue

            category_clean = classify_osm_category(tags, industry)

            # Build address from tags if available
            addr_parts = []
            if tags.get("addr:housenumber") and tags.get("addr:street"):
                addr_parts.append(f"{tags.get('addr:housenumber')} {tags.get('addr:street')}")
            elif tags.get("addr:street"):
                addr_parts.append(tags.get("addr:street"))
            if tags.get("addr:city"):
                addr_parts.append(tags.get("addr:city"))
            if tags.get("addr:postcode"):
                addr_parts.append(tags.get("addr:postcode"))

            formatted_address = ", ".join(addr_parts) if addr_parts else f"{city}, {country}"

            website = tags.get("website") or tags.get("contact:website") or tags.get("url")
            osm_id = el.get("id")
            osm_type = el.get("type", "node")
            map_url = f"https://www.openstreetmap.org/{osm_type}/{osm_id}"

            item = CompetitorItem(
                name=name,
                address=formatted_address,
                latitude=float(el_lat),
                longitude=float(el_lon),
                category=category_clean,
                website_url=website,
                map_url=map_url,
                provider="OpenStreetMap Overpass",
                retrieved_at=retrieval_iso,
                place_id=f"osm_{osm_type}_{osm_id}",
            )

            # Check if it matches the specific industry
            if matches_industry(tags, name, industry):
                items.append(item)
            else:
                fallback_companies.append(item)

        # If specific industry query returned few results, supplement with general corporate offices
        # so the user always sees real mapped commercial businesses in that city area
        if len(items) < min(limit, 10) and fallback_companies:
            needed = min(limit, 25) - len(items)
            items.extend(fallback_companies[:needed])

        final_items = items[:limit]

        _osm_cache[cache_key] = (now, final_items)
        return final_items, False
