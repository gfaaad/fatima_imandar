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


class FxService:

    @classmethod
    async def get_latest_rates(cls, base: str = "INR") -> FxRateResponse:
        """
        Fetch latest reference exchange rates from Frankfurter API with local TTL cache.
        """
        base_clean = base.strip().upper()
        now = time.time()

        if base_clean in _fx_cache:
            ts, cached_rates = _fx_cache[base_clean]
            if now - ts < settings.CACHE_TTL_FX:
                logger.info(f"Serving FX rates for {base_clean} from cache")
                return cached_rates

        retrieval_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        rates: Dict[str, float] = {}
        rate_date = time.strftime("%Y-%m-%d", time.gmtime())
        source_note = "European Central Bank via Frankfurter API (AED pegged to USD via CBUAE)"

        try:
            url = f"{settings.FRANKFURTER_API_URL}/latest?base={base_clean}"
            async with httpx.AsyncClient(timeout=settings.HTTP_TIMEOUT_SECONDS) as client:
                res = await client.get(url)

            if res.status_code == 200:
                data = res.json()
                rate_date = data.get("date", rate_date)
                raw_rates = data.get("rates", {})
                rates[base_clean] = 1.0
                for curr, val in raw_rates.items():
                    rates[curr] = float(val)

                # Compute AED if USD is present
                if "USD" in rates and "AED" not in rates:
                    rates["AED"] = round(rates["USD"] * AED_USD_PEG, 6)
                elif base_clean == "USD" and "AED" not in rates:
                    rates["AED"] = AED_USD_PEG
            else:
                logger.warning(f"Frankfurter API returned {res.status_code}, using fallback rates.")
                rates = FALLBACK_INR_RATES.copy()
                source_note += " [Fallback Benchmarks]"

        except Exception as exc:
            logger.warning(f"Failed to fetch live FX from Frankfurter: {exc}, using fallback rates.")
            rates = FALLBACK_INR_RATES.copy()
            source_note += " [Fallback Benchmarks]"

        response = FxRateResponse(
            base=base_clean,
            date=rate_date,
            rates=rates,
            source=source_note,
            retrieved_at=retrieval_iso,
            cached=False,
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
        """
        Convert monetary amount from source currency to target currency using ECB/Frankfurter reference rates.
        """
        src = from_currency.strip().upper()
        tgt = to_currency.strip().upper()

        retrieval_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        if src == tgt:
            return FxConvertResponse(
                source_currency=src,
                target_currency=tgt,
                amount=amount,
                converted_amount=round(amount, 2),
                rate=1.0,
                date=time.strftime("%Y-%m-%d", time.gmtime()),
                source="Direct 1:1 Identity",
                disclaimer="Exact identity conversion.",
                retrieved_at=retrieval_iso,
            )

        # Fetch rates based on source currency
        fx_rates = await cls.get_latest_rates(base=src)

        if tgt in fx_rates.rates:
            rate = fx_rates.rates[tgt]
        elif src == "AED" and tgt == "USD":
            rate = 1.0 / AED_USD_PEG
        elif src == "AED":
            # Convert AED -> USD -> target
            usd_rates = await cls.get_latest_rates(base="USD")
            rate_usd_to_tgt = usd_rates.rates.get(tgt, 1.0)
            rate = (1.0 / AED_USD_PEG) * rate_usd_to_tgt
        else:
            # Indirect conversion via USD
            usd_rates = await cls.get_latest_rates(base="USD")
            rate_src_to_usd = fx_rates.rates.get("USD", 1.0)
            rate_usd_to_tgt = usd_rates.rates.get(tgt, 1.0)
            rate = rate_src_to_usd * rate_usd_to_tgt

        converted_amount = round(amount * rate, 2)

        return FxConvertResponse(
            source_currency=src,
            target_currency=tgt,
            amount=amount,
            converted_amount=converted_amount,
            rate=round(rate, 6),
            date=fx_rates.date,
            source=fx_rates.source,
            disclaimer=fx_rates.disclaimer,
            retrieved_at=retrieval_iso,
        )
