"""Model Registry for the ARGUS Machine Learning Pipeline.

Manages caching, loading, and inspection of trained model artifacts and metadata.
Prevents redundant disk I/O on hot API endpoints.
"""

import json
import logging
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
import joblib

from app.ml.config import MODEL_ARTIFACT_PATH, MODEL_METADATA_PATH

logger = logging.getLogger("argus.ml.registry")

_MODEL_PIPELINE = None
_MODEL_METADATA: Optional[Dict[str, Any]] = None


def is_model_available() -> bool:
    """Check if the serialized model artifact exists on disk."""
    return MODEL_ARTIFACT_PATH.exists() and MODEL_ARTIFACT_PATH.is_file()


def load_model_pipeline(force_reload: bool = False):
    """Load and cache the trained ML pipeline artifact from disk.
    
    Returns:
        The fitted scikit-learn Pipeline, or None if not found.
    """
    global _MODEL_PIPELINE
    if _MODEL_PIPELINE is not None and not force_reload:
        return _MODEL_PIPELINE

    if not is_model_available():
        logger.warning(f"Model artifact not found at {MODEL_ARTIFACT_PATH}")
        return None

    try:
        logger.info(f"Loading ML pipeline from {MODEL_ARTIFACT_PATH}")
        _MODEL_PIPELINE = joblib.load(MODEL_ARTIFACT_PATH)
        return _MODEL_PIPELINE
    except Exception as exc:
        logger.error(f"Failed to load model artifact: {exc}", exc_info=True)
        return None


def get_model_metadata(force_reload: bool = False) -> Optional[Dict[str, Any]]:
    """Load and cache the model metadata JSON."""
    global _MODEL_METADATA
    if _MODEL_METADATA is not None and not force_reload:
        return _MODEL_METADATA

    if not MODEL_METADATA_PATH.exists():
        logger.warning(f"Model metadata not found at {MODEL_METADATA_PATH}")
        return None

    try:
        with open(MODEL_METADATA_PATH, "r", encoding="utf-8") as f:
            _MODEL_METADATA = json.load(f)
        return _MODEL_METADATA
    except Exception as exc:
        logger.error(f"Failed to load model metadata: {exc}")
        return None


def get_model_and_metadata() -> Tuple[Any, Optional[Dict[str, Any]]]:
    """Retrieve both the active model pipeline and its metadata."""
    pipeline = load_model_pipeline()
    metadata = get_model_metadata()
    return pipeline, metadata
