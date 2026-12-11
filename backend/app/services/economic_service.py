"""
World Bank Indicators API Service.
Retrieves macroeconomic indicators (GDP, GDP per capita, Population, Inflation, etc.)
from the public World Bank Data API with local 24-hour caching.
"""

import asyncio
import re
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

WDI_SOURCE = "World Bank World Development Indicators"
WGI_SOURCE = "World Bank Worldwide Governance Indicators"
WGI_URL = "https://www.worldbank.org/en/publication/worldwide-governance-indicators"

# Indicator registry. `wb_source` is the World Bank API source id (2 = WDI, 3 = WGI).
# `industries` lists industry keywords for which the indicator is a relevant market proxy
# ("*" = always relevant). Every value is fetched live; nothing is hard-coded.
INDICATOR_DEFINITIONS = {
    # --- Core macro (keys used by existing UI; keep stable) ---
    "gdp": {"id": "NY.GDP.MKTP.CD", "name": "Gross Domestic Product (GDP)", "format": "currency_billions",
            "unit": "current US$", "category": "macro", "wb_source": 2, "industries": ["*"]},
    "gdp_per_capita": {"id": "NY.GDP.PCAP.CD", "name": "GDP Per Capita", "format": "currency_exact",
                       "unit": "current US$", "category": "macro", "wb_source": 2, "industries": ["*"]},
    "gdp_growth": {"id": "NY.GDP.MKTP.KD.ZG", "name": "GDP Growth (Annual %)", "format": "rate",
                   "unit": "%", "category": "macro", "wb_source": 2, "industries": ["*"]},
    "population": {"id": "SP.POP.TOTL", "name": "Total Population", "format": "population",
                   "unit": "people", "category": "macro", "wb_source": 2, "industries": ["*"]},
    "population_growth": {"id": "SP.POP.GROW", "name": "Population Growth (Annual %)", "format": "rate",
                          "unit": "%", "category": "macro", "wb_source": 2, "industries": ["*"]},
    "inflation": {"id": "FP.CPI.TOTL.ZG", "name": "Inflation, Consumer Prices (Annual %)", "format": "rate",
                  "unit": "%", "category": "macro", "wb_source": 2, "industries": ["*"]},
    "unemployment": {"id": "SL.UEM.TOTL.ZS", "name": "Unemployment (% of labour force, ILO est.)",
                     "format": "percentage", "unit": "% of labour force", "category": "labour", "wb_source": 2,
                     "industries": ["*"], "status": "estimate"},
    # --- Trade & investment ---
    "trade_pct_gdp": {"id": "NE.TRD.GNFS.ZS", "name": "Trade (% of GDP)", "format": "percentage",
                      "unit": "% of GDP", "category": "trade", "wb_source": 2, "industries": ["*"]},
    "fdi_inflows_pct_gdp": {"id": "BX.KLT.DINV.WD.GD.ZS", "name": "FDI Net Inflows (% of GDP)",
                            "format": "percentage", "unit": "% of GDP", "category": "investment", "wb_source": 2,
                            "industries": ["*"]},
    # --- Industry-specific market proxies ---
    "internet_users": {"id": "IT.NET.USER.ZS", "name": "Individuals Using the Internet (% of population)",
                       "format": "percentage", "unit": "% of population", "category": "industry", "wb_source": 2,
                       "industries": ["software", "saas", "ai", "e-commerce", "edtech", "fintech", "retail", "tech"]},
    "high_tech_exports": {"id": "TX.VAL.TECH.MF.ZS", "name": "High-Technology Exports (% of manufactured exports)",
                          "format": "percentage", "unit": "% of manufactured exports", "category": "industry",
                          "wb_source": 2, "industries": ["software", "saas", "ai", "manufacturing", "tech", "hardware"]},
    "private_credit_pct_gdp": {"id": "FS.AST.PRVT.GD.ZS", "name": "Domestic Credit to Private Sector (% of GDP)",
                               "format": "percentage", "unit": "% of GDP", "category": "industry", "wb_source": 2,
                               "industries": ["fintech", "finance", "bank", "insur", "real estate"]},
    "health_expenditure_pct_gdp": {"id": "SH.XPD.CHEX.GD.ZS", "name": "Current Health Expenditure (% of GDP)",
                                   "format": "percentage", "unit": "% of GDP", "category": "industry",
                                   "wb_source": 2, "industries": ["health", "medtech", "pharma", "biotech"]},
    "manufacturing_va_pct_gdp": {"id": "NV.IND.MANF.ZS", "name": "Manufacturing Value Added (% of GDP)",
                                 "format": "percentage", "unit": "% of GDP", "category": "industry", "wb_source": 2,
                                 "industries": ["manufactur", "logistics", "industrial", "hardware"]},
    # --- Governance (WGI 0-100 percentile-style scores; higher = better) ---
    "wgi_political_stability": {"id": "GOV_WGI_PV.SC", "name": "Political Stability & Absence of Violence (WGI score 0-100)",
                                "format": "score", "unit": "score 0-100", "category": "governance", "wb_source": 3,
                                "industries": ["*"], "status": "estimate"},
    "wgi_regulatory_quality": {"id": "GOV_WGI_RQ.SC", "name": "Regulatory Quality (WGI score 0-100)",
                               "format": "score", "unit": "score 0-100", "category": "governance", "wb_source": 3,
                               "industries": ["*"], "status": "estimate"},
    "wgi_rule_of_law": {"id": "GOV_WGI_RL.SC", "name": "Rule of Law (WGI score 0-100)", "format": "score",
                        "unit": "score 0-100", "category": "governance", "wb_source": 3, "industries": ["*"],
                        "status": "estimate"},
    "wgi_government_effectiveness": {"id": "GOV_WGI_GE.SC", "name": "Government Effectiveness (WGI score 0-100)",
                                     "format": "score", "unit": "score 0-100", "category": "governance",
                                     "wb_source": 3, "industries": ["*"], "status": "estimate"},
    "wgi_control_of_corruption": {"id": "GOV_WGI_CC.SC", "name": "Control of Corruption (WGI score 0-100)",
                                  "format": "score", "unit": "score 0-100", "category": "governance",
                                  "wb_source": 3, "industries": ["*"], "status": "estimate"},
}


def indicators_for_industry(industry: Optional[str]) -> List[str]:
    """Indicator keys relevant to an industry: all generic ones plus matching proxies."""
    ind = (industry or "").lower()
    keys = []
    for key, d in INDICATOR_DEFINITIONS.items():
        tags = d.get("industries", ["*"])
        # Match tags at word starts so "tech" does not match "fintech" and "ai" not "retail".
        word_start = [r"(?<![a-z])" + re.escape(t) for t in tags if t != "*"]
        if "*" in tags or (ind and any(re.search(pat, ind) for pat in word_start)):
            keys.append(key)
    return keys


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

    if fmt_type == "score":
        return f"{val:.1f} / 100"

    if fmt_type == "rate":  # year-on-year change: signed
        sign = "+" if val > 0 else ""
        return f"{sign}{val:.2f}%"

    if fmt_type == "percentage":  # level / share: unsigned
        return f"{val:.2f}%"

    return f"{val:,.2f}"


async def _fetch_series(client: httpx.AsyncClient, iso3: str, defn: dict, attempts: int = 2):
    """Fetch the recent series for one indicator. Returns (points, last_updated) or raises."""
    url = f"{settings.WORLD_BANK_API_URL}/country/{iso3}/indicator/{defn['id']}"
    params = {"format": "json", "per_page": 12}
    if defn.get("wb_source", 2) != 2:
        params["source"] = defn["wb_source"]
    last_exc: Optional[Exception] = None
    for attempt in range(attempts):
        try:
            res = await client.get(url, params=params)
            if res.status_code != 200:
                raise ValueError(f"HTTP {res.status_code}")
            data = res.json()  # the API occasionally returns an empty/HTML body
            if not (isinstance(data, list) and len(data) >= 2 and isinstance(data[1], list)):
                raise ValueError("no data points")
            return data[1], (data[0] or {}).get("lastupdated")
        except Exception as exc:
            last_exc = exc
            await asyncio.sleep(0.4 * (attempt + 1))
    raise last_exc or ValueError("unknown error")


class EconomicService:

    @classmethod
    async def get_country_indicators(cls, country_code: str, keys: Optional[List[str]] = None) -> CountryEconomicProfile:
        """Fetch indicators for one country (all registry indicators by default).

        Failed indicators are reported as `data_status="unavailable"` with value None and
        listed in `unavailable_indicators`; no substitute value is ever invented.
        """
        code = country_code.strip().upper()
        meta = COUNTRY_ISO_MAP.get(code, {"iso2": code, "iso3": code, "name": code})
        wanted = [k for k in (keys or INDICATOR_DEFINITIONS.keys()) if k in INDICATOR_DEFINITIONS]
        cache_key = code if keys is None else f"{code}:{','.join(sorted(wanted))}"

        now = time.time()
        if cache_key in _economic_cache:
            ts, cached_profile = _economic_cache[cache_key]
            ttl = settings.CACHE_TTL_FAILURE if cached_profile.unavailable_indicators else settings.CACHE_TTL_ECONOMIC
            if now - ts < ttl:
                return cached_profile.model_copy(update={"cached": True})

        retrieval_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        target = meta.get("iso3") or code
        sem = asyncio.Semaphore(6)

        async with httpx.AsyncClient(timeout=settings.HTTP_TIMEOUT_SECONDS) as client:
            async def one(key: str):
                defn = INDICATOR_DEFINITIONS[key]
                async with sem:
                    try:
                        points, last_updated = await _fetch_series(client, target, defn)
                        return key, points, last_updated, None
                    except Exception as exc:
                        return key, [], None, exc

            results = await asyncio.gather(*(one(k) for k in wanted))

        indicators: Dict[str, EconomicIndicatorItem] = {}
        unavailable: List[str] = []
        for key, points, last_updated, err in results:
            defn = INDICATOR_DEFINITIONS[key]
            history = [{"year": str(pt.get("date")), "value": float(pt["value"])}
                       for pt in points if pt.get("value") is not None]
            latest = history[0] if history else None
            if err is not None or latest is None:
                if err is not None:
                    logger.warning("World Bank %s for %s unavailable: %s", defn["id"], code, err)
                unavailable.append(key)
            is_wgi = defn.get("wb_source") == 3
            indicators[key] = EconomicIndicatorItem(
                indicator_id=defn["id"],
                indicator_name=defn["name"],
                value=latest["value"] if latest else None,
                formatted_value=format_indicator_value(latest["value"] if latest else None, defn["format"]),
                year=latest["year"] if latest else None,
                source=WGI_SOURCE if is_wgi else WDI_SOURCE,
                retrieved_at=retrieval_iso,
                unit=defn.get("unit"),
                category=defn.get("category"),
                source_url=WGI_URL if is_wgi else f"https://data.worldbank.org/indicator/{defn['id']}",
                source_last_updated=last_updated,
                data_status=("unavailable" if latest is None else defn.get("status", "actual")),
                frequency="annual",
                history=history[:10],
            )

        profile = CountryEconomicProfile(
            country_code=code,
            country_name=meta["name"],
            indicators=indicators,
            retrieved_at=retrieval_iso,
            cached=False,
            unavailable_indicators=unavailable,
        )
        # Do not cache a profile where everything failed (likely an outage).
        if len(unavailable) < len(wanted):
            _economic_cache[cache_key] = (now, profile)
        return profile

    @classmethod
    async def compare_countries(cls, country_codes: List[str], keys: Optional[List[str]] = None) -> EconomicComparisonResponse:
        """Compare economic profiles across multiple countries (fetched concurrently)."""
        retrieval_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        clean = [c.strip().upper() for c in country_codes if c.strip()]
        profiles = await asyncio.gather(*(cls.get_country_indicators(c, keys) for c in clean))

        countries_dict: Dict[str, CountryEconomicProfile] = {}
        # One entry per requested country, keyed by its ISO-2 code (no duplicate ISO-3 aliases).
        for clean_code, profile in zip(clean, profiles):
            meta = COUNTRY_ISO_MAP.get(clean_code) or {}
            countries_dict[meta.get("iso2") or clean_code] = profile

        return EconomicComparisonResponse(
            countries=countries_dict,
            indicators_meta={k: v["name"] for k, v in INDICATOR_DEFINITIONS.items()},
            source="World Bank API (WDI + WGI)",
            retrieved_at=retrieval_iso,
        )
