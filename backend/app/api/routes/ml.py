"""FastAPI routes for ARGUS Machine Learning Readiness Prediction and Model Inspection.

Provides versioned endpoints:
- POST /api/v1/ml/readiness-prediction: Generates ML-assisted readiness scores with disclosures.
- GET  /api/v1/ml/model-info: Returns champion model metadata, training configuration, and test metrics.
- GET  /api/v1/ml/dataset-audit: Returns the latest Kaggle dataset discovery and quality audit.
"""

import json
import logging
from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.auth import require_session
from app.core.errors import AppError

from app.ml.config import (
    DATASET_AUDIT_PATH,
)
from app.ml.data_loader import discover_and_audit_datasets, summarize_audit
from app.ml.model_registry import get_model_metadata, is_model_available
from app.ml.predict import predict_readiness
from app.ml.schemas import (
    DatasetAuditResponse,
    MlPredictionResponse,
    MlProfileRequest,
    ModelMetadataResponse,
)

logger = logging.getLogger("argus.api.ml")

router = APIRouter(prefix="/ml", tags=["Machine Learning"])


@router.post(
    "/readiness-prediction",
    response_model=MlPredictionResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate ML Expansion Readiness Score",
    description="Predicts continuous regulatory expansion readiness score (0-100) using a trained surrogate regressor.",
)
def predict_ml_readiness(payload: MlProfileRequest) -> MlPredictionResponse:
    """Predict expansion readiness score with explainability and surrogate disclosures."""
    if not is_model_available():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ML model artifact is currently unavailable. Please run training pipeline first.",
        )

    # Convert request model to profile dictionary
    profile_dict: Dict[str, Any] = {
        "industry": payload.industry,
        "business_model": payload.business_model,
        "current_employees": payload.team_size,
        "team_size": payload.team_size,
        "annual_revenue_usd": payload.annual_revenue,
        "expansion_budget_usd": payload.budget,
        "budget": payload.budget,
        "timeline_months": payload.timeline_months,
        "primary_objective": payload.strategic_goals or "market_expansion",
        "factor_weights": payload.weights,
        "total_foreign_workers": payload.total_foreign_workers,
        "total_local_workers": payload.total_local_workers,
        # The UI offers "201+ employees"; the model was trained on "201-500 employees".
        "company_size": "201-500 employees" if (payload.company_size or "").startswith("201") else payload.company_size,
        "dominant_work_mode": payload.work_mode,
    }

    try:
        prediction = predict_readiness(
            profile=profile_dict,
            country=payload.country,
            weights=payload.weights,
        )
    except ValueError as val_err:
        # predict_readiness raises ValueError only for messages written for the caller
        # (unknown country, invalid profile), so it is safe to return.
        raise AppError(str(val_err), status.HTTP_400_BAD_REQUEST, "invalid_profile")
    except Exception:
        logger.exception("ML inference failed")
        raise AppError("Score prediction failed. Please retry.", 500, "inference_failed")
    return MlPredictionResponse(**prediction)


@router.get(
    "/model-info",
    response_model=ModelMetadataResponse,
    summary="Get ML Model Metadata & Metrics",
    description="Inspects active model parameters, cross-validation metrics, and architecture details.",
)
def get_model_info() -> ModelMetadataResponse:
    """Retrieve metadata, parameters, and held-out test metrics of the active champion model."""
    metadata = get_model_metadata()
    if not metadata:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No trained model metadata found. Model may not have been trained yet.",
        )

    return ModelMetadataResponse(
        model_name=metadata.get("champion_algorithm", "HistGradientBoostingRegressor"),
        model_version=metadata.get("model_version", "1.0.0"),
        trained_at=metadata.get("trained_at", "N/A"),
        features=metadata.get("features", []),
        training_samples=metadata.get("training_samples", 0),
        test_samples=metadata.get("test_samples", 0),
        test_metrics=metadata.get("metrics", {}),
        surrogate_teacher=metadata.get("surrogate_teacher", "ARGUS 6-Pillar Deterministic Scoring Engine"),
        disclaimer=metadata.get(
            "disclaimer",
            "Surrogate approximation of ARGUS deterministic rules; not empirical commercial venture outcome.",
        ),
    )


def _public_audit(audit_data: Dict[str, Any]) -> DatasetAuditResponse:
    # Never expose absolute server paths to clients.
    files = [{k: v for k, v in f.items() if k not in {"path", "extracted_to"}} for f in audit_data.get("files", [])]
    return DatasetAuditResponse(
        status=audit_data.get("status", "scanned"),
        datasets_detected=audit_data.get("datasets_detected", 0),
        country_coverage=audit_data.get("country_coverage", {}),
        files=files,
        recommendations=[r for r in audit_data.get("recommendations", []) if r],
    )


@router.get(
    "/dataset-audit",
    response_model=DatasetAuditResponse,
    summary="Latest dataset discovery audit (read-only)",
)
def get_dataset_audit() -> DatasetAuditResponse:
    """Returns the last stored audit. GET never scans, extracts or writes files."""
    if not DATASET_AUDIT_PATH.exists():
        raise AppError("No dataset audit has been run yet.", status.HTTP_404_NOT_FOUND, "audit_not_found")
    raw = json.loads(DATASET_AUDIT_PATH.read_text(encoding="utf-8"))
    return _public_audit({**summarize_audit(raw), "status": "stored"})


@router.post(
    "/dataset-audit/refresh",
    dependencies=[Depends(require_session)],  # writes files on the server
    response_model=DatasetAuditResponse,
    summary="Re-scan dataset folders and store a new audit",
)
def refresh_dataset_audit() -> DatasetAuditResponse:
    return _public_audit(discover_and_audit_datasets())
