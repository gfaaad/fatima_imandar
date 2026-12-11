"""
OpenStreetMap business search: Overpass API first, Photon as the fallback.

Both are free community services, so requests are made one at a time with back-off, servers
that just failed are skipped for a while, identical searches share one request, and results
are cached. Data is licensed under ODbL.
"""

import asyncio
import json
import logging
import math
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import httpx

from app.core.config import settings
from app.schemas.competitor import CompetitorItem
from app.services.geo_analytics import haversine_km
from app.services.industry_taxonomy import IndustryProfile, matches_industry, profile_for, tags_match

logger = logging.getLogger("argus.osm")

EXCLUDED_OFFICE_TYPES = {
    "government", "diplomatic", "embassy", "consulate", "political_party", "ngo", "religion",
    "association", "charity", "administrative", "foundation", "union",
}

EXCLUDED_NAME_KEYWORDS = (
    "embassy", "consulate", "ministry of", "department of", "high commission", "police",
    "parliament", "prime minister", "presidency",
)

# Independent public services with worldwide data. lz4./z.overpass-api.de are the same service as
# overpass-api.de, and overpass.osm.ch only holds Switzerland (it answers "no results" elsewhere).
FALLBACK_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

OVERPASS_LABEL = "OpenStreetMap Overpass"
PHOTON_LABEL = "OpenStreetMap via Photon (fallback)"
PHOTON_URL = "https://photon.komoot.io"
PHOTON_MAX = 50
OVERPASS_MAX = 400
CONTEXT_MAX = 25

OVERPASS_BUDGET_S = 10.0     # total time spent on Overpass before falling back
BACKOFF_S = 1.5              # doubled per retry
ENDPOINT_COOLDOWN_S = 120.0  # skip a failed server for this long
STALE_MAX_AGE_S = 30 * 86400
DISK_CACHE_ENTRIES = 200

_RETRYABLE = {429, 502, 503, 504}
_PLACE_TYPES = {"city", "town", "village", "suburb", "quarter", "neighbourhood", "borough", "district",
                "municipality", "island", "locality"}


class OverpassError(Exception):
    """OpenStreetMap services could not answer. The message is written for end users."""


class OverpassRateLimitError(OverpassError):
    """Every OpenStreetMap server answered HTTP 429."""


class CityNotFoundError(Exception):
    """The requested city does not exist in the selected country."""


@dataclass
class OsmResult:
    """matched: industry businesses, nearest first. context: other nearby companies."""
    matched: List[CompetitorItem]
    context: List[CompetitorItem]
    source: str
    retrieved_at: str
    cached: bool = False
    stale: bool = False
    truncated: bool = False  # the provider's result cap was hit
    # Photon returns the nearest places, so a capped result is still complete up to this distance.
    complete_radius_km: Optional[float] = None


_osm_cache: Dict[str, Tuple[float, OsmResult]] = {}
_geocode_cache: Dict[Tuple[str, str], Tuple[str, float, float]] = {}
_endpoint_down: Dict[str, Tuple[float, str]] = {}
_in_flight: Dict[str, "asyncio.Task[OsmResult]"] = {}

_DISK_CACHE = settings.upload_path.parent / "osm_last_good.json"


# ---------------------------------------------------------------------------
# Last good result on disk, used only when every provider is down
# ---------------------------------------------------------------------------

def _disk_cache_load() -> dict:
    try:
        data = json.loads(_DISK_CACHE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _disk_cache_get(key: str) -> Optional[OsmResult]:
    if settings.ENVIRONMENT == "test":
        return None
    entry = _disk_cache_load().get(key)
    if not isinstance(entry, dict) or time.time() - entry.get("saved", 0) > STALE_MAX_AGE_S:
        return None
    try:
        return OsmResult(
            matched=[CompetitorItem(**i) for i in entry["matched"]],
            context=[CompetitorItem(**i) for i in entry["context"]],
            source=entry["source"], retrieved_at=entry["retrieved_at"], cached=True, stale=True,
            truncated=entry["truncated"], complete_radius_km=entry["complete_radius_km"],
        )
    except (KeyError, TypeError, ValueError):
        return None


def _disk_cache_put(key: str, result: OsmResult) -> None:
    if settings.ENVIRONMENT == "test":
        return
    data = {k: v for k, v in _disk_cache_load().items() if isinstance(v, dict)}
    data[key] = {
        "saved": time.time(), "source": result.source, "retrieved_at": result.retrieved_at,
        "truncated": result.truncated, "complete_radius_km": result.complete_radius_km,
        "matched": [i.model_dump() for i in result.matched], "context": [i.model_dump() for i in result.context],
    }
    newest = sorted(data.items(), key=lambda kv: kv[1].get("saved", 0), reverse=True)[:DISK_CACHE_ENTRIES]
    try:
        _DISK_CACHE.parent.mkdir(parents=True, exist_ok=True)
        tmp = _DISK_CACHE.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(newest)), encoding="utf-8")
        tmp.replace(_DISK_CACHE)
    except OSError as exc:
        logger.warning("Could not write OSM cache: %s", type(exc).__name__)


# ---------------------------------------------------------------------------
# Providers
# ---------------------------------------------------------------------------

def _user_agent() -> str:
    """OSM policy: identify the application; include a real contact when configured."""
    contact = settings.OSM_CONTACT.strip()
    return f"ARGUS-Expansion-Advisor/1.1 ({contact})" if contact else "ARGUS-Expansion-Advisor/1.1"


def _headers() -> Dict[str, str]:
    return {"User-Agent": _user_agent(), "Accept": "application/json"}


def build_overpass_query(profile: IndustryProfile, bbox: Tuple[float, float, float, float]) -> str:
    """Industry businesses first, then a few general companies shown as context.

    Tag keys and values come only from the taxonomy, never from user input.
    """
    box = ",".join(str(round(v, 4)) for v in bbox)
    lines = []
    for key, values in profile.tags:
        cond = f'["{key}"~"^({"|".join(sorted(values))})$"]' if values else f'["{key}"]'
        lines.append(f'  nwr{cond}["name"]({box});')
    main = "(\n" + "\n".join(lines) + f"\n);\nout center {OVERPASS_MAX};\n" if lines else ""
    return f'[out:json][timeout:12];\n{main}nwr["office"~"^(company|yes|corporate|headquarters)$"]["name"]({box});\nout center 100;\n'


async def _ask_overpass(client: httpx.AsyncClient, endpoint: str, query: str) -> Tuple[Optional[list], str, bool]:
    """One request. Returns (elements, error, retryable)."""
    try:
        response = await client.post(endpoint, data={"data": query}, headers=_headers())
    except httpx.HTTPError as exc:
        return None, type(exc).__name__, False
    if "banned" in response.text[:400].lower():
        return None, "banned", False
    if response.status_code != 200:
        code = response.status_code
        return None, "429" if code == 429 else f"HTTP {code}", code in _RETRYABLE
    try:
        data = response.json()
    except ValueError:
        # An Overpass server whose database is down answers 200 with an HTML error page.
        return None, "non-JSON response", False
    if not isinstance(data, dict) or not isinstance(data.get("elements"), list):
        return None, "unexpected payload", False
    if not data["elements"] and "error" in str(data.get("remark", "")).lower():
        return None, "query timed out on the server", False  # 200 with a "runtime error" remark
    return data["elements"], "", False


async def _query_overpass(query: str) -> Tuple[Optional[list], List[str]]:
    """Ask each server in turn, retrying an overloaded one once after a pause."""
    endpoints = list(dict.fromkeys([settings.OVERPASS_API_URL, *FALLBACK_ENDPOINTS]))
    errors: List[str] = []
    deadline = time.monotonic() + OVERPASS_BUDGET_S
    async with httpx.AsyncClient(timeout=httpx.Timeout(12.0, connect=4.0)) as client:
        for endpoint in endpoints:
            down_at, reason = _endpoint_down.get(endpoint, (0.0, ""))
            if reason and time.monotonic() - down_at < ENDPOINT_COOLDOWN_S:
                errors.append(reason)
                continue
            error = "time budget used"
            for attempt in range(2):
                remaining = deadline - time.monotonic()
                if remaining <= 1:
                    break
                try:
                    elements, error, retryable = await asyncio.wait_for(_ask_overpass(client, endpoint, query), remaining)
                except asyncio.TimeoutError:
                    elements, error, retryable = None, "timeout", False
                if elements is not None:
                    _endpoint_down.pop(endpoint, None)
                    return elements, []
                if not retryable or attempt:
                    break
                await asyncio.sleep(BACKOFF_S * 2 ** attempt)
            errors.append(error)
            if error != "time budget used":
                _endpoint_down[endpoint] = (time.monotonic(), error)
    return None, errors


async def _photon_elements(profile: IndustryProfile, lat: float, lng: float, radius_m: int) -> Optional[list]:
    """Nearest named places carrying the industry's OSM tags, converted to Overpass-shaped elements.

    Returns None when Photon is unavailable. At most PHOTON_MAX places per request, nearest first.
    """
    industry_tags = [f"{k}:{v}" for k, values in profile.tags for v in sorted(values)] + \
                    [k for k, values in profile.tags if not values]
    requests = [t for t in (industry_tags, ["office:company", "office:yes"]) if t]
    elements: Dict[str, dict] = {}
    answered = False
    async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=4.0)) as client:
        for index, tags in enumerate(requests):
            params = [("lat", lat), ("lon", lng), ("radius", radius_m / 1000), ("limit", PHOTON_MAX), ("lang", "en")]
            try:
                response = await client.get(f"{PHOTON_URL}/reverse", params=params + [("osm_tag", t) for t in tags],
                                            headers=_headers())
                response.raise_for_status()
                features = response.json().get("features", [])
            except (httpx.HTTPError, ValueError, AttributeError) as exc:
                logger.warning("Photon request failed: %s", type(exc).__name__)
                if index == 0:
                    return None  # without the industry request the answer would be misleading
                continue
            answered = True
            for feature in features:
                props = feature.get("properties") or {}
                coords = (feature.get("geometry") or {}).get("coordinates") or []
                if len(coords) != 2 or not props.get("osm_key"):
                    continue
                osm_type = {"N": "node", "W": "way", "R": "relation"}.get(props.get("osm_type"), "node")
                # Unnamed places are dropped later, but count towards the result cap.
                element_tags = {"name": props.get("name") or "", props["osm_key"]: props.get("osm_value", "yes")}
                for src, dst in (("street", "addr:street"), ("housenumber", "addr:housenumber"),
                                 ("city", "addr:city"), ("postcode", "addr:postcode")):
                    if props.get(src):
                        element_tags[dst] = props[src]
                elements[f"{osm_type}{props.get('osm_id')}"] = {
                    "type": osm_type, "id": props.get("osm_id"), "lat": coords[1], "lon": coords[0], "tags": element_tags}
    return list(elements.values()) if answered else None


async def geocode_city(country_code: str, country_name: str, city: str) -> Tuple[str, float, float]:
    """Find a city inside one country. Returns (name, lat, lng)."""
    key = (country_code, city.strip().lower())
    if key in _geocode_cache:
        return _geocode_cache[key]
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=4.0)) as client:
            params = {"q": f"{city}, {country_name}", "limit": 15, "osm_tag": "place", "lang": "en"}
            try:
                response = await client.get(f"{PHOTON_URL}/api/", headers=_headers(), params=params)
            except httpx.TransportError:  # one retry: the public server drops the odd connection
                response = await client.get(f"{PHOTON_URL}/api/", headers=_headers(), params=params)
        response.raise_for_status()
        features = response.json().get("features", [])
    except (httpx.HTTPError, ValueError, AttributeError) as exc:
        logger.warning("City lookup failed: %s", type(exc).__name__)
        raise OverpassError("The city lookup service is not responding. Retry in a minute, or use one of the preset cities.")
    for feature in features:
        props = feature.get("properties") or {}
        coords = (feature.get("geometry") or {}).get("coordinates") or []
        if (props.get("countrycode", "").upper() == country_code and props.get("osm_value") in _PLACE_TYPES
                and len(coords) == 2):
            found = (props.get("name") or city, float(coords[1]), float(coords[0]))
            _geocode_cache[key] = found
            return found
    raise CityNotFoundError(f"“{city}” was not found in {country_name}. Check the spelling or the selected country.")


# ---------------------------------------------------------------------------
# Normalisation
# ---------------------------------------------------------------------------

def classify_osm_category(tags: Dict[str, str]) -> str:
    """Readable category from the element's own tags."""
    office = tags.get("office", "").lower()
    amenity = tags.get("amenity", "").lower()
    industrial = tags.get("industrial", "").lower()
    craft = tags.get("craft", "").lower()

    if office in ("it", "software", "web_design", "telecommunication"):
        return "IT & Software"
    if office in ("financial", "financial_services", "financial_advisor", "bank", "insurance", "investment") or amenity == "bank":
        return "Financial Services"
    if office in ("logistics", "courier", "shipping", "freight", "transport", "moving_company") or industrial in ("warehouse", "logistics") or amenity == "post_depot":
        return "Logistics & Supply Chain"
    if industrial or craft or tags.get("man_made") == "works":
        return "Manufacturing & Industrial"
    if office in ("consulting", "lawyer", "advertising", "advertising_agency", "marketing", "accountant", "tax_advisor"):
        return "Professional Services"
    if amenity == "coworking_space" or office == "coworking":
        return "Coworking & Innovation Hub"
    if office in ("company", "corporate", "headquarters", "yes"):
        return "Company office"
    if tags.get("shop"):
        shop = tags["shop"].replace("_", " ")
        return "Shop" if shop == "yes" else f"Shop: {shop}"
    value = office or amenity or tags.get("healthcare", "") or tags.get("tourism", "")
    return value.replace("_", " ").capitalize() if value and value != "yes" else "Mapped business"


def _to_item(el: dict, city: str, country: str, source: str, retrieved_at: str) -> Optional[CompetitorItem]:
    tags = el.get("tags") or {}
    name = (tags.get("name:en") or tags.get("name") or "").strip()
    if len(name) < 2 or tags.get("office", "").lower() in EXCLUDED_OFFICE_TYPES:
        return None
    if any(k in name.lower() for k in EXCLUDED_NAME_KEYWORDS):
        return None
    center = el.get("center") or {}
    lat, lon = el.get("lat", center.get("lat")), el.get("lon", center.get("lon"))
    if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    street = " ".join(p for p in (tags.get("addr:housenumber"), tags.get("addr:street")) if p) if tags.get("addr:street") else ""
    address = ", ".join(p for p in (street, tags.get("addr:city"), tags.get("addr:postcode")) if p)
    osm_type, osm_id = el.get("type", "node"), el.get("id")
    return CompetitorItem(
        name=name,
        address=address or f"{city}, {country}",
        latitude=float(lat),
        longitude=float(lon),
        category=classify_osm_category(tags),
        website_url=tags.get("website") or tags.get("contact:website") or tags.get("url"),
        map_url=f"https://www.openstreetmap.org/{osm_type}/{osm_id}",
        provider=source,
        retrieved_at=retrieved_at,
        place_id=f"osm_{osm_type}_{osm_id}",
    )


class OsmService:
    MIN_RADIUS_M = 1500
    MAX_RADIUS_M = 8000  # larger boxes time out on public Overpass servers

    @classmethod
    def effective_radius(cls, radius_meters: int) -> int:
        return max(cls.MIN_RADIUS_M, min(int(radius_meters), cls.MAX_RADIUS_M))

    @classmethod
    async def search_competitors(cls, country: str, city: str, industry: str, lat: float, lng: float,
                                 radius_meters: int = 5000) -> OsmResult:
        radius = cls.effective_radius(radius_meters)
        key = f"osm2:{profile_for(industry).key}:{industry.strip().lower()}:{round(lat, 3)}:{round(lng, 3)}:{radius}"
        hit = _osm_cache.get(key)
        if hit and time.time() - hit[0] < settings.CACHE_TTL_COMPETITORS:
            return OsmResult(**{**hit[1].__dict__, "cached": True})

        task = _in_flight.get(key)
        if task is None or task.done() or task.get_loop() is not asyncio.get_running_loop():
            task = asyncio.create_task(cls._fetch(key, country, city, industry, lat, lng, radius))
            _in_flight[key] = task
            task.add_done_callback(lambda t: _in_flight.pop(key, None) if _in_flight.get(key) is t else None)
        # shield: one browser tab closing must not cancel the search for the others
        return await asyncio.shield(task)

    @classmethod
    async def _fetch(cls, key: str, country: str, city: str, industry: str, lat: float, lng: float,
                     radius: int) -> OsmResult:
        profile = profile_for(industry)
        dlat = radius / 111320.0
        dlng = radius / (111320.0 * max(0.1, math.cos(math.radians(lat))))
        elements, errors = await _query_overpass(
            build_overpass_query(profile, (lat - dlat, lng - dlng, lat + dlat, lng + dlng)))
        source, cap = OVERPASS_LABEL, OVERPASS_MAX
        if elements is None:
            logger.warning("Overpass unavailable (%s); using Photon", "; ".join(errors))
            elements = await _photon_elements(profile, lat, lng, radius)
            source, cap = PHOTON_LABEL, PHOTON_MAX
        if elements is None:
            stale = _disk_cache_get(key)
            if stale:
                logger.warning("OpenStreetMap services unavailable; serving the result saved at %s", stale.retrieved_at)
                return stale
            if errors and all(e == "429" for e in errors):
                raise OverpassRateLimitError("OpenStreetMap servers are busy (rate limit 429). Wait a minute, then retry.")
            raise OverpassError("The public OpenStreetMap servers (Overpass and Photon) are unavailable right now. "
                                "Retry in a minute.")

        retrieved_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        matched: List[CompetitorItem] = []
        context: List[CompetitorItem] = []
        seen = set()
        industry_distances: List[float] = []
        for el in elements:
            if (not profile.tags or tags_match(el.get("tags") or {}, profile)) and isinstance(el.get("lat"), (int, float)):
                industry_distances.append(haversine_km(lat, lng, el["lat"], el["lon"]))
            item = _to_item(el, city, country, source, retrieved_at)
            if item is None:
                continue
            distance = haversine_km(lat, lng, item.latitude, item.longitude)
            # Same name at the same spot is one business mapped twice; elsewhere it is another branch.
            spot = (item.name.lower(), round(item.latitude, 3), round(item.longitude, 3))
            if distance > radius / 1000 or spot in seen:
                continue
            seen.add(spot)
            item.distance_km = round(distance, 2)
            item.industry_match = matches_industry(el.get("tags") or {}, item.name, industry)
            (matched if item.industry_match else context).append(item)
        matched.sort(key=lambda i: i.distance_km or 0.0)
        context.sort(key=lambda i: i.distance_km or 0.0)

        truncated = len(industry_distances) >= cap
        result = OsmResult(matched=matched, context=context[:CONTEXT_MAX], source=source, retrieved_at=retrieved_at,
                           truncated=truncated,
                           complete_radius_km=max(industry_distances) if truncated and source == PHOTON_LABEL else None)
        _osm_cache[key] = (time.time(), result)
        if matched or context:
            _disk_cache_put(key, result)
        return result
