"""
Preprocessing Pipelines and Column Transformers.
Encapsulates all categorical encoding and numeric scaling to strictly prevent data leakage.
"""

from typing import Any
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.ml.config import (
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
)


def build_preprocessor() -> ColumnTransformer:
    """
    Constructs a ColumnTransformer that scales numerical features and
    one-hot encodes categorical attributes with unknown-value handling.
    """
    numeric_transformer = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
        ]
    )

    categorical_transformer = Pipeline(
        steps=[
            (
                "encoder",
                OneHotEncoder(
                    handle_unknown="ignore",
                    sparse_output=False,
                ),
            ),
        ]
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, NUMERIC_FEATURES),
            ("cat", categorical_transformer, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )

    return preprocessor


def build_full_pipeline(regressor: Any) -> Pipeline:
    """
    Wraps the column preprocessor and the chosen estimator into an atomic Scikit-Learn Pipeline.
    """
    preprocessor = build_preprocessor()
    pipeline = Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("regressor", regressor),
        ]
    )
    return pipeline


def build_preprocessor_pipeline() -> ColumnTransformer:
    """Alias for build_preprocessor matching test imports."""
    return build_preprocessor()

