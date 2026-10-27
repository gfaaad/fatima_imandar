"""
World Bank Indicators API Service.
Retrieves macroeconomic indicators (GDP, GDP per capita, Population, Inflation, etc.)
from the public World Bank Data API with local 24-hour caching.
"""

import time
import logging
from typing import Dict, List, Optional, Tuple
import httpx

from app.core.config import settings
from app.schemas.economic import (
    EconomicIndicatorItem,
    CountryEconomicProfile,
    EconomicComparisonResponse,
)

logger = logging.getLogger("argus.economic")

# In-memory TTL cache for country economic profiles
# Key: country_code -> (timestamp, CountryEconomicProfile)
_economic_cache: Dict[str, Tuple[float, CountryEconomicProfile]] = {}

# Documented World Bank Indicator Codes
INDICATOR_DEFINITIONS = {
    "gdp": {
        "id": "NY.GDP.MKTP.CD",
        "name": "Gross Domestic Product (GDP)",
        "format": "currency_billions",
    },
    "gdp_per_capita": {
        "id": "NY.GDP.PCAP.CD",
        "name": "GDP Per Capita",
        "format": "currency_exact",
    },
    "population": {
        "id": "SP.POP.TOTL",
        "name": "Total Population",
        "format": "population",
    },
    "population_growth": {
        "id": "SP.POP.GROW",
        "name": "Population Growth (Annual %)",
        "format": "percentage",
    },
    "inflation": {
        "id": "FP.CPI.TOTL.ZG",
        "name": "Inflation, Consumer Prices (Annual %)",
        "format": "percentage",
    },
    "trade_pct_gdp": {
        "id": "NE.TRD.GNFS.ZS",
        "name": "Trade (% of GDP)",
        "format": "percentage",
    },
}

COUNTRY_ISO_MAP = {
    "SG": {"iso2": "SG", "iso3": "SGP", "name": "Singapore"},
    "SGP": {"iso2": "SG", "iso3": "SGP", "name": "Singapore"},
    "AE": {"iso2": "AE", "iso3": "ARE", "name": "United Arab Emirates"},
    "ARE": {"iso2": "AE", "iso3": "ARE", "name": "United Arab Emirates"},
    "DE": {"iso2": "DE", "iso3": "DEU", "name": "Germany"},
    "DEU": {"iso2": "DE", "iso3": "DEU", "name": "Germany"},
    "IN": {"iso2": "IN", "iso3": "IND", "name": "India"},
    "IND": {"iso2": "IN", "iso3": "IND", "name": "India"},
    "GB": {"iso2": "GB", "iso3": "GBR", "name": "United Kingdom"},
    "GBR": {"iso2": "GB", "iso3": "GBR", "name": "United Kingdom"},
    "US": {"iso2": "US", "iso3": "USA", "name": "United States"},
    "USA": {"iso2": "US", "iso3": "USA", "name": "United States"},
}


def format_indicator_value(val: Optional[float], fmt_type: str) -> str:
    """Format raw indicator numeric value for user display."""
    if val is None:
        return "N/A"

    if fmt_type == "currency_billions":
        if abs(val) >= 1_000_000_000_000:
            return f"${val / 1_000_000_000_000:.2f} Trillion"
        if abs(val) >= 1_000_000_000:
            return f"${val / 1_000_000_000:.2f} Billion"
        return f"${val:,.0f}"

    if fmt_type == "currency_exact":
        return f"${val:,.0f}"

    if fmt_type == "population":
        if val >= 1_000_000_000:
            return f"{val / 1_000_000_000:.2f} Billion"
        if val >= 1_000_000:
            return f"{val / 1_000_000:.2f} Million"
        return f"{val:,.0f}"

    if fmt_type == "percentage":
        sign = "+" if val > 0 else ""
        return f"{sign}{val:.2f}%"

    return f"{val:,.2f}"


class EconomicService:

    @classmethod
    async def get_country_indicators(cls, country_code: str) -> CountryEconomicProfile:
        """
        Fetch all key indicators for a given country from World Bank API.
        """
        code = country_code.strip().upper()
        meta = COUNTRY_ISO_MAP.get(code, {"iso2": code, "iso3": code, "name": code})

        # Check cache
        now = time.time()
        if code in _economic_cache:
            ts, cached_profile = _economic_cache[code]
            if now - ts < settings.CACHE_TTL_ECONOMIC:
                logger.info(f"Serving World Bank indicators for {code} from cache")
                return cached_profile

        retrieval_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        indicators_result: Dict[str, EconomicIndicatorItem] = {}

        country_target = meta.get("iso3") or meta.get("iso2") or code

        async with httpx.AsyncClient(timeout=settings.HTTP_TIMEOUT_SECONDS) as client:
            for key, defn in INDICATOR_DEFINITIONS.items():
                ind_id = defn["id"]
                url = f"{settings.WORLD_BANK_API_URL}/country/{country_target}/indicator/{ind_id}?format=json&per_page=10"

                raw_val: Optional[float] = None
                rep_year: Optional[str] = None

                try:
                    res = await client.get(url)
                    if res.status_code == 200:
                        data = res.json()
                        # World Bank returns [page_info, [data_points]]
                        if isinstance(data, list) and len(data) >= 2 and isinstance(data[1], list):
                            points = data[1]
                            for pt in points:
                                if pt.get("value") is not None:
                                    raw_val = float(pt["value"])
                                    rep_year = str(pt.get("date", ""))
                                    break
                except Exception as exc:
                    logger.warning(f"Failed to fetch {ind_id} for {code}: {exc}")

                indicators_result[key] = EconomicIndicatorItem(
                    indicator_id=ind_id,
                    indicator_name=defn["name"],
                    value=raw_val,
                    formatted_value=format_indicator_value(raw_val, defn["format"]),
                    year=rep_year,
                    retrieved_at=retrieval_iso,
                )

        profile = CountryEconomicProfile(
            country_code=code,
            country_name=meta["name"],
            indicators=indicators_result,
            retrieved_at=retrieval_iso,
            cached=False,
        )

        _economic_cache[code] = (now, profile)
        return profile

    @classmethod
    async def compare_countries(cls, country_codes: List[str]) -> EconomicComparisonResponse:
        """
        Compare economic profiles across multiple target countries.
        """
        retrieval_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        countries_dict: Dict[str, CountryEconomicProfile] = {}

        for code in country_codes:
            clean_code = code.strip().upper()
            if not clean_code:
                continue
            profile = await cls.get_country_indicators(clean_code)
            countries_dict[clean_code] = profile
            meta = COUNTRY_ISO_MAP.get(clean_code)
            if meta:
                iso2 = meta.get("iso2")
                if iso2 and iso2 not in countries_dict:
                    countries_dict[iso2] = profile
                iso3 = meta.get("iso3")
                if iso3 and iso3 not in countries_dict:
                    countries_dict[iso3] = profile

        indicators_meta = {
            k: v["name"] for k, v in INDICATOR_DEFINITIONS.items()
        }

        return EconomicComparisonResponse(
            countries=countries_dict,
            indicators_meta=indicators_meta,
            source="World Bank Indicators API",
            retrieved_at=retrieval_iso,
        )
