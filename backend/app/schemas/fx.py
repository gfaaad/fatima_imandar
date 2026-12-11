"""
Pydantic schemas for foreign exchange rates and budget conversions via Frankfurter API.
"""

from typing import Dict, Optional
from pydantic import BaseModel, Field


class FxRateResponse(BaseModel):
    base: str = Field(..., description="Base reference currency code (e.g. 'INR', 'USD', 'EUR')")
    date: str = Field(..., description="Reference rate date (YYYY-MM-DD) from central bank")
    rates: Dict[str, float] = Field(..., description="Exchange rates relative to base currency")
    source: str = Field(
        default="European Central Bank via Frankfurter API (AED pegged to USD via CBUAE)",
        description="Official rate reference source"
    )
    disclaimer: str = Field(
        default="Reference exchange rates published for business planning and economic modeling. Not guaranteed transaction or retail remittance rates.",
        description="Legal and financial disclaimer"
    )
    retrieved_at: str = Field(..., description="ISO 8601 UTC timestamp of retrieval")
    cached: bool = Field(False, description="Whether rates were served from local TTL cache")
    is_fallback: bool = Field(
        False,
        description="True when the live provider failed and built-in reference rates were used instead",
    )


class FxConvertRequest(BaseModel):
    amount: float = Field(..., gt=0, description="Monetary amount to convert")
    from_currency: str = Field(..., pattern=r"^[A-Za-z]{3}$", description="Source currency code (e.g. INR)")
    to_currency: str = Field(..., pattern=r"^[A-Za-z]{3}$", description="Target currency code (e.g. SGD, AED, EUR)")


class FxConvertResponse(BaseModel):
    source_currency: str = Field(..., description="Source currency code")
    target_currency: str = Field(..., description="Target currency code")
    amount: float = Field(..., description="Input amount")
    converted_amount: float = Field(..., description="Converted amount in target currency")
    rate: float = Field(..., description="Applied conversion exchange rate")
    date: str = Field(..., description="Rate reference date")
    source: str = Field(..., description="Rate provider source")
    disclaimer: str = Field(..., description="Planning disclaimer")
    retrieved_at: str = Field(..., description="ISO 8601 UTC timestamp of conversion calculation")
    is_fallback: bool = Field(False, description="True if fallback reference rates were used")
