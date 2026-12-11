"""
Foreign Exchange (FX) Service using Frankfurter API (European Central Bank reference rates).
Handles live reference exchange rates between INR and SGD, AED, EUR, USD, and currency conversion.
"""

import time
import logging
from typing import Dict, Optional, Tuple
import httpx

from app.core.config import settings
from app.schemas.fx import FxRateResponse, FxConvertResponse

logger = logging.getLogger("argus.fx")

# In-memory TTL cache for FX rates
# Key: base_currency -> (timestamp, FxRateResponse)
_fx_cache: Dict[str, Tuple[float, FxRateResponse]] = {}

# Official UAE Central Bank fixed peg (1 USD = 3.6725 AED)
AED_USD_PEG = 3.6725

# Baseline reference fallback rates in case of network interruption
FALLBACK_INR_RATES = {
    "INR": 1.0,
    "USD": 0.01198,
    "EUR": 0.01102,
    "SGD": 0.01605,
    "AED": 0.04399,  # 0.01198 * 3.6725
    "GBP": 0.00945,
}


class UnsupportedCurrencyError(ValueError):
    pass


def _fallback_rates(base: str) -> Optional[Dict[str, float]]:
    """Re-express the INR-relative reference table relative to `base`.

    Returns None if `base` is not in the reference table.
    """
    if base not in FALLBACK_INR_RATES:
        return None
    base_per_inr = FALLBACK_INR_RATES[base]
    return {cur: round(val / base_per_inr, 6) for cur, val in FALLBACK_INR_RATES.items()}


class FxService:

    @classmethod
    async def get_latest_rates(cls, base: str = "INR") -> FxRateResponse:
        """
        Fetch latest ECB reference rates from Frankfurter with a TTL cache.

        On provider failure, built-in reference rates are returned with
        `is_fallback=True`; they are cached only briefly (CACHE_TTL_FAILURE).
        """
        base_clean = base.strip().upper()
        now = time.time()

        if base_clean in _fx_cache:
            ts, cached_rates = _fx_cache[base_clean]
            ttl = settings.CACHE_TTL_FAILURE if cached_rates.is_fallback else settings.CACHE_TTL_FX
            if now - ts < ttl:
                return cached_rates.model_copy(update={"cached": True})

        retrieval_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        rates: Dict[str, float] = {}
        rate_date = time.strftime("%Y-%m-%d", time.gmtime())
        source_note = "European Central Bank via Frankfurter API (AED pegged to USD via CBUAE)"
        is_fallback = False

        try:
            url = f"{settings.FRANKFURTER_API_URL}/latest"
            async with httpx.AsyncClient(timeout=settings.HTTP_TIMEOUT_SECONDS) as client:
                res = await client.get(url, params={"base": base_clean})
            if res.status_code == 200:
                data = res.json()
                rate_date = data.get("date", rate_date)
                rates[base_clean] = 1.0
                for curr, val in data.get("rates", {}).items():
                    rates[curr] = float(val)
                # The ECB does not publish AED; derive it from the official USD peg.
                if "USD" in rates and "AED" not in rates:
                    rates["AED"] = round(rates["USD"] * AED_USD_PEG, 6)
            elif res.status_code in (400, 404, 422) and base_clean == "AED":
                # AED as a base: derive from USD rates through the peg.
                usd = await cls.get_latest_rates("USD")
                rates = {cur: round(val / AED_USD_PEG, 6) for cur, val in usd.rates.items()}
                rates["AED"] = 1.0
                rate_date, source_note, is_fallback = usd.date, usd.source, usd.is_fallback
            elif res.status_code in (400, 404, 422):
                raise UnsupportedCurrencyError(f"Currency '{base_clean}' is not supported by the rate provider.")
            else:
                logger.warning("Frankfurter API returned %s; using reference rates.", res.status_code)
                is_fallback = True
        except UnsupportedCurrencyError:
            raise
        except Exception as exc:
            logger.warning("Failed to fetch live FX from Frankfurter: %s; using reference rates.", type(exc).__name__)
            is_fallback = True

        if is_fallback and not rates:
            fb = _fallback_rates(base_clean)
            if fb is None:
                raise UnsupportedCurrencyError(
                    f"Live rates are unavailable and '{base_clean}' has no built-in reference rate."
                )
            rates = fb
            rate_date = "reference"
            source_note = "Built-in reference rates (live provider unavailable; not current market rates)"

        response = FxRateResponse(
            base=base_clean,
            date=rate_date,
            rates=rates,
            source=source_note,
            retrieved_at=retrieval_iso,
            cached=False,
            is_fallback=is_fallback,
        )
        _fx_cache[base_clean] = (now, response)
        return response

    @classmethod
    async def convert(
        cls,
        amount: float,
        from_currency: str,
        to_currency: str,
    ) -> FxConvertResponse:
        """Convert an amount using the source currency's reference rate table."""
        src = from_currency.strip().upper()
        tgt = to_currency.strip().upper()
        retrieval_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        if src == tgt:
            return FxConvertResponse(
                source_currency=src, target_currency=tgt, amount=amount,
                converted_amount=round(amount, 2), rate=1.0,
                date=time.strftime("%Y-%m-%d", time.gmtime()),
                source="Identity conversion", disclaimer="Same currency.",
                retrieved_at=retrieval_iso,
            )

        fx_rates = await cls.get_latest_rates(base=src)
        if tgt not in fx_rates.rates:
            raise UnsupportedCurrencyError(f"No exchange rate available from {src} to {tgt}.")
        rate = fx_rates.rates[tgt]

        return FxConvertResponse(
            source_currency=src,
            target_currency=tgt,
            amount=amount,
            converted_amount=round(amount * rate, 2),
            rate=round(rate, 6),
            date=fx_rates.date,
            source=fx_rates.source,
            disclaimer=fx_rates.disclaimer,
            retrieved_at=retrieval_iso,
            is_fallback=fx_rates.is_fallback,
        )
