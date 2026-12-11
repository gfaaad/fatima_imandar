"""
FastAPI routes for Foreign Exchange Reference Rates and Conversions (Frankfurter / ECB).
"""

from fastapi import APIRouter, Query, status

from app.core.errors import AppError

from app.schemas.fx import FxRateResponse, FxConvertRequest, FxConvertResponse
from app.services.fx_service import FxService, UnsupportedCurrencyError

router = APIRouter(prefix="/fx", tags=["Foreign Exchange"])


@router.get(
    "/latest",
    response_model=FxRateResponse,
    summary="Get latest reference foreign exchange rates",
    description="Retrieve European Central Bank reference exchange rates via Frankfurter API with AED pegged rate.",
)
async def get_latest_fx_rates(
    base: str = Query("INR", pattern=r"^[A-Za-z]{3}$", description="Base currency code (e.g. 'INR', 'USD', 'EUR')")
):
    try:
        return await FxService.get_latest_rates(base=base)
    except UnsupportedCurrencyError as exc:
        raise AppError(str(exc), status.HTTP_400_BAD_REQUEST, "unsupported_currency")


@router.post(
    "/convert",
    response_model=FxConvertResponse,
    summary="Convert budget amount between currencies",
    description="Convert monetary amounts from home currency to target country currency using latest reference rates.",
)
async def convert_currency(request: FxConvertRequest):
    try:
        return await FxService.convert(
            amount=request.amount,
            from_currency=request.from_currency,
            to_currency=request.to_currency,
        )
    except UnsupportedCurrencyError as exc:
        raise AppError(str(exc), status.HTTP_400_BAD_REQUEST, "unsupported_currency")
