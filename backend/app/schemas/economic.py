"""
Pydantic schemas for World Bank economic indicators and country comparison data.
"""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class EconomicIndicatorItem(BaseModel):
    indicator_id: str = Field(..., description="World Bank indicator code (e.g. NY.GDP.MKTP.CD)")
    indicator_name: str = Field(..., description="Human-readable indicator title")
    value: Optional[float] = Field(None, description="Raw numeric indicator value")
    formatted_value: str = Field(..., description="Display-ready formatted value with unit")
    year: Optional[str] = Field(None, description="Reporting year of the latest recorded data point")
    source: str = Field(
        default="World Bank National Accounts Data & Development Indicators",
        description="Official primary data source"
    )
    retrieved_at: str = Field(..., description="ISO 8601 UTC timestamp of retrieval")
    unit: Optional[str] = Field(None, description="Unit of measure, e.g. 'current US$', '% of GDP'")
    category: Optional[str] = Field(None, description="Indicator group, e.g. 'macro', 'trade', 'governance'")
    source_url: Optional[str] = Field(None, description="Public page for this indicator")
    source_last_updated: Optional[str] = Field(None, description="Date the provider last updated the series")
    data_status: Literal["actual", "estimate", "forecast", "unavailable"] = Field(
        "actual", description="Reported actual, estimate, forecast, or unavailable (provider returned nothing)"
    )
    frequency: Optional[str] = Field(None, description="Publication frequency, e.g. 'annual'")
    history: List[Dict[str, Any]] = Field(
        default_factory=list, description="Recent observations [{'year': '2024', 'value': ...}], newest first"
    )


class CountryEconomicProfile(BaseModel):
    country_code: str = Field(..., description="ISO-2 or ISO-3 country code")
    country_name: str = Field(..., description="Full country name")
    indicators: Dict[str, EconomicIndicatorItem] = Field(
        default_factory=dict,
        description="Map of indicator key to indicator data point"
    )
    retrieved_at: str = Field(..., description="ISO 8601 UTC timestamp of profile retrieval")
    cached: bool = Field(False, description="Whether data was served from cache")
    unavailable_indicators: List[str] = Field(
        default_factory=list, description="Indicator keys the provider could not supply (no value substituted)"
    )


class EconomicComparisonResponse(BaseModel):
    countries: Dict[str, CountryEconomicProfile] = Field(
        default_factory=dict,
        description="Country profiles keyed by ISO country code"
    )
    indicators_meta: Dict[str, str] = Field(
        default_factory=dict,
        description="Description of indicator metrics included in comparison"
    )
    source: str = Field(default="World Bank API", description="Data provider")
    retrieved_at: str = Field(..., description="ISO 8601 UTC timestamp of retrieval")
    notice: str = Field(
        default="Economic indicators reflect latest annual figures published by the World Bank. Values are historical reported benchmarks, not real-time intraday market indices.",
        description="Data interpretation note"
    )
