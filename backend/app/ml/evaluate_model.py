"""
Model Evaluation, Baseline Benchmarking, and Explainability Reporting.
"""

from typing import Any, Dict, List
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def evaluate_regression_predictions(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    baseline_pred: np.ndarray,
) -> Dict[str, Any]:
    """
    Computes standard regression metrics (MAE, RMSE, R2) for candidate vs. baseline.
    """
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    r2 = float(r2_score(y_true, y_pred))

    base_mae = float(mean_absolute_error(y_true, baseline_pred))
    base_rmse = float(np.sqrt(mean_squared_error(y_true, baseline_pred)))
    base_r2 = float(r2_score(y_true, baseline_pred))

    return {
        "candidate": {
            "mae": round(mae, 4),
            "rmse": round(rmse, 4),
            "r2_score": round(r2, 4),
        },
        "baseline_dummy_mean": {
            "mae": round(base_mae, 4),
            "rmse": round(base_rmse, 4),
            "r2_score": round(base_r2, 4),
        },
        "improvements": {
            "mae_reduction": round(base_mae - mae, 4),
            "rmse_reduction": round(base_rmse - rmse, 4),
            "r2_delta": round(r2 - base_r2, 4),
        },
    }


from sklearn.inspection import permutation_importance


def extract_feature_importances(
    pipeline: Any,
    X_val: Any = None,
    y_val: Any = None,
    top_k: int = 10,
) -> List[Dict[str, Any]]:
    """
    Extracts top feature importances from the fitted pipeline regressor.
    Uses native feature_importances_ if available (e.g. RandomForest),
    or falls back to permutation_importance (e.g. HistGradientBoosting).
    """
    try:
        regressor = pipeline.named_steps["regressor"]
        preprocessor = pipeline.named_steps["preprocessor"]

        if hasattr(regressor, "feature_importances_"):
            feature_names = preprocessor.get_feature_names_out()
            importances = regressor.feature_importances_
            sorted_indices = np.argsort(importances)[::-1]

            results = []
            for idx in sorted_indices[:top_k]:
                clean_name = feature_names[idx].replace("num__", "").replace("cat__", "")
                results.append({
                    "feature": clean_name,
                    "importance_weight": round(float(importances[idx]), 4),
                })
            return results

        elif X_val is not None and y_val is not None:
            # Compute permutation importance on validation set
            perm = permutation_importance(
                pipeline,
                X_val,
                y_val,
                n_repeats=5,
                random_state=42,
                scoring="neg_root_mean_squared_error",
            )
            importances = perm.importances_mean
            feature_names = list(X_val.columns) if hasattr(X_val, "columns") else [f"feat_{i}" for i in range(len(importances))]
            sorted_indices = np.argsort(importances)[::-1]

            results = []
            for idx in sorted_indices[:top_k]:
                results.append({
                    "feature": feature_names[idx],
                    "importance_weight": round(float(importances[idx]), 4),
                })
            return results

        return []
    except Exception:
        return []

