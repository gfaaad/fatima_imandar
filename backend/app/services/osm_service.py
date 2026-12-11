"""
OpenStreetMap Overpass API Service.
Retrieves real mapped businesses, corporate offices, and tech centers from OSM.
Adheres strictly to OpenStreetMap Acceptable Use Policy, rate limits, and ODbL attribution.
"""

import asyncio
import math
import re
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


PHOTON_URL = "https://photon.komoot.io/api/"
PHOTON_LABEL = "OpenStreetMap via Photon (fallback)"

_DISK_CACHE = settings.upload_path.parent / "osm_last_good.json"


def _disk_cache_get(key: str) -> Optional[list]:
    if settings.ENVIRONMENT == "test":
        return None
    try:
        import json
        return json.loads(_DISK_CACHE.read_text(encoding="utf-8")).get(key)
    except (OSError, ValueError):
        return None


def _disk_cache_put(key: str, items: list) -> None:
    """Keep the last successful result per search so outages of the free OSM services degrade to dated data."""
    if settings.ENVIRONMENT == "test":
        return
    import json
    try:
        data = json.loads(_DISK_CACHE.read_text(encoding="utf-8")) if _DISK_CACHE.exists() else {}
    except (OSError, ValueError):
        data = {}
    data[key] = items
    try:
        _DISK_CACHE.parent.mkdir(parents=True, exist_ok=True)
        tmp = _DISK_CACHE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        tmp.replace(_DISK_CACHE)
    except OSError as exc:
        logger.warning("Could not write OSM cache: %s", type(exc).__name__)


async def _race_overpass(endpoints: List[str], query: str, headers: Dict[str, str]) -> Tuple[Optional[list], Optional[str]]:
    """Query all Overpass mirrors at once and return the first valid result (public mirrors fail often)."""
    errors: List[str] = []

    async def one(client: httpx.AsyncClient, endpoint: str) -> list:
        response = await client.post(endpoint, data={"data": query}, headers=headers)
        if response.status_code == 429:
            raise OverpassRateLimitError("rate limited")
        if "banned" in response.text[:400].lower():
            raise ValueError("banned")
        if response.status_code != 200:
            raise ValueError(f"HTTP {response.status_code}")
        try:
            data = response.json()  # overloaded mirrors answer 200 with an HTML error page
        except ValueError:
            raise ValueError("non-JSON response")
        if not isinstance(data, dict) or "elements" not in data:
            raise ValueError("unexpected payload")
        return data["elements"]

    async with httpx.AsyncClient(timeout=httpx.Timeout(12.0, connect=5.0)) as client:
        tasks = {asyncio.create_task(one(client, ep)): ep for ep in endpoints}
        rate_limited = False
        try:
            for fut in asyncio.as_completed(tasks):
                try:
                    return await fut, None
                except OverpassRateLimitError:
                    rate_limited = True
                    errors.append("429")
                except Exception as exc:  # timeouts, HTTP errors, bad payloads
                    errors.append(type(exc).__name__ if not str(exc) else str(exc))
        finally:
            for t in tasks:
                t.cancel()
    if rate_limited and len(errors) == len(endpoints) and all(e == "429" for e in errors):
        return None, "429"
    return None, "; ".join(errors[:6])


async def _photon_elements(industry: str, country: str, bbox: Tuple[float, float, float, float],
                           headers: Dict[str, str]) -> Optional[list]:
    """Fallback: Photon (komoot) text search over OSM offices/coworking within the same box.

    Photon is a text search, so coverage is a subset of what Overpass would return; results
    are converted to Overpass-shaped elements and labelled with their source.
    """
    s, w, n, e = bbox
    words = [t for t in re.split(r"[^A-Za-z]+", industry) if len(t) > 2][:2] or ["company"]
    # Few requests per search: Photon is a free community service with fair-use limits.
    queries = [(words[0], ("osm_tag", "office")), ("company", ("osm_tag", "office")),
               ("coworking", ("osm_tag", "amenity:coworking_space"))]
    params_base = {"limit": 50, "bbox": f"{w},{s},{e},{n}", "lat": (s + n) / 2, "lon": (w + e) / 2}
    elements: Dict[str, dict] = {}
    ok = False
    async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=4.0)) as client:
        async def run(term: str, tag: Tuple[str, str]):
            r = await client.get(PHOTON_URL, params={**params_base, "q": term, tag[0]: tag[1]}, headers=headers)
            r.raise_for_status()
            return r.json().get("features", [])
        results = await asyncio.gather(*(run(t, f) for t, f in queries), return_exceptions=True)
    for res in results:
        if isinstance(res, Exception):
            continue
        ok = True
        for f in res:
            pr = f.get("properties", {})
            coords = (f.get("geometry") or {}).get("coordinates") or []
            if len(coords) != 2 or not pr.get("name"):
                continue
            lon, lat = coords
            if not (s <= lat <= n and w <= lon <= e):
                continue
            osm_type = {"N": "node", "W": "way", "R": "relation"}.get(pr.get("osm_type"), "node")
            tags = {"name": pr["name"], pr.get("osm_key", "office"): pr.get("osm_value", "yes")}
            for src, dst in (("street", "addr:street"), ("housenumber", "addr:housenumber"),
                             ("city", "addr:city"), ("postcode", "addr:postcode")):
                if pr.get(src):
                    tags[dst] = pr[src]
            elements[f"{osm_type}{pr.get('osm_id')}"] = {"type": osm_type, "id": pr.get("osm_id"), "lat": lat, "lon": lon, "tags": tags}
    return list(elements.values()) if ok else None


def _user_agent() -> str:
    """OSM policy: identify the application; include a real contact when configured."""
    contact = settings.OSM_CONTACT.strip()
    return f"ARGUS-Expansion-Advisor/1.1 ({contact})" if contact else "ARGUS-Expansion-Advisor/1.1"


class OsmService:
    MIN_RADIUS_M = 1500
    MAX_RADIUS_M = 8000  # larger bounding boxes time out on public Overpass servers

    @classmethod
    def effective_radius(cls, radius_meters: int) -> int:
        return max(cls.MIN_RADIUS_M, min(int(radius_meters), cls.MAX_RADIUS_M))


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
        search_radius = cls.effective_radius(radius_meters)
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
            "User-Agent": _user_agent(),
            "Accept": "application/json",
        }

        retrieval_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        # Build list of endpoints to try: primary first, followed by fallbacks
        endpoints_to_try = [settings.OVERPASS_API_URL]
        for ep in FALLBACK_ENDPOINTS:
            if ep not in endpoints_to_try:
                endpoints_to_try.append(ep)

        raw_elements, last_error = await _race_overpass(endpoints_to_try, overpass_query, headers)
        source_label = "OpenStreetMap Overpass"
        if raw_elements is None:
            logger.warning("All Overpass endpoints failed (%s); falling back to Photon", last_error)
            raw_elements = await _photon_elements(industry, country, (s, w, n, e), headers)
            source_label = PHOTON_LABEL
        if raw_elements is None:
            stale = _disk_cache_get(cache_key)
            if stale:
                logger.warning("OSM providers unavailable; serving last good result for %s", cache_key)
                return [CompetitorItem(**it) for it in stale], True
            if last_error and "banned" in last_error:
                raise OverpassError(
                    "overpass-api.de has banned this network's IP address, and the other OpenStreetMap servers are "
                    "unavailable. Use the Google Places provider (needs GOOGLE_PLACES_API_KEY), set OVERPASS_API_URL to "
                    "your own Overpass instance, or retry from another network."
                )
            if last_error == "429":
                raise OverpassRateLimitError(
                    "OpenStreetMap Overpass server is busy (rate limit 429). Please wait a moment before querying."
                )
            raise OverpassError(
                "Public OpenStreetMap servers (Overpass and Photon) are currently overloaded or unavailable. "
                "Please retry in a minute."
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
                provider=source_label,
                retrieved_at=retrieval_iso,
                place_id=f"osm_{osm_type}_{osm_id}",
            )

            # Check if it matches the specific industry
            if matches_industry(tags, name, industry):
                item.industry_match = True
                items.append(item)
            else:
                item.industry_match = False
                fallback_companies.append(item)

        # If specific industry query returned few results, supplement with general corporate offices
        # so the user always sees real mapped commercial businesses in that city area
        if len(items) < min(limit, 10) and fallback_companies:
            needed = min(limit, 25) - len(items)
            items.extend(fallback_companies[:needed])

        final_items = items[:limit]

        _osm_cache[cache_key] = (now, final_items)
        if final_items:
            _disk_cache_put(cache_key, [it.model_dump() for it in final_items])
        return final_items, False
