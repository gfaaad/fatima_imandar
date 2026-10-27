"""
ARGUS Machine Learning Configuration & Feature Definitions.
"""

from pathlib import Path
from typing import Dict, List

# Core Directory Paths
ML_DIR = Path(__file__).resolve().parent
APP_DIR = ML_DIR.parent
BACKEND_DIR = APP_DIR.parent
ROOT_DIR = BACKEND_DIR.parent

DATASET_DIR = ROOT_DIR / "dataset"
DATASETS_DIR = ROOT_DIR / "datasets"
DISCOVERY_DIRS = [DATASETS_DIR, DATASET_DIR]
DERIVED_DATA_DIR = ML_DIR / "derived_data"
REPORTS_DIR = ML_DIR / "reports"
ARTIFACTS_DIR = ML_DIR / "artifacts"


MODEL_ARTIFACT_PATH = ARTIFACTS_DIR / "argus_readiness_model.joblib"
MODEL_METADATA_PATH = ARTIFACTS_DIR / "model_metadata.json"
DATASET_AUDIT_PATH = REPORTS_DIR / "dataset_audit.json"
EVALUATION_REPORT_PATH = REPORTS_DIR / "evaluation_report.json"
EVALUATION_REPORT_MD = REPORTS_DIR / "evaluation_report.md"

# Canonical jurisdictions
CANONICAL_COUNTRIES: Dict[str, str] = {
    "SG": "Singapore",
    "AE": "United Arab Emirates",
    "DE": "Germany",
}

# Country name to ISO-2 lookup
COUNTRY_NAME_TO_ISO: Dict[str, str] = {
    "singapore": "SG",
    "sg": "SG",
    "sgp": "SG",
    "united arab emirates": "AE",
    "uae": "AE",
    "dubai": "AE",
    "are": "AE",
    "ae": "AE",
    "germany": "DE",
    "deutschland": "DE",
    "deu": "DE",
    "de": "DE",
}

# Industry Categories
SUPPORTED_INDUSTRIES: List[str] = [
    "Software / SaaS",
    "FinTech",
    "E-commerce",
    "Retail",
    "Manufacturing",
    "Logistics",
    "Healthcare",
    "Consulting / Professional Services",
    "EdTech",
    "Food / Hospitality",
    "Other",
]

# Business Models
SUPPORTED_BUSINESS_MODELS: List[str] = [
    "B2B",
    "B2C",
    "B2B2C",
    "Marketplace",
    "Subscription",
    "Physical Product",
    "Services",
]

# Numeric & Categorical Feature Names
NUMERIC_FEATURES: List[str] = [
    "expansion_budget_usd",
    "current_employees",
    "annual_revenue_usd",
    "total_foreign_workers",
    "total_local_workers",
    "timeline_months",
    "weights_market",
    "weights_cost",
    "weights_labour",
    "weights_regulatory",
    "weights_risk",
    "weights_business_environment",
    "gdp_per_capita_usd",
    "corporate_tax_rate",
    "ease_of_business_score",
]

CATEGORICAL_FEATURES: List[str] = [
    "industry",
    "business_model",
    "company_size",
    "target_country_code",
    "primary_objective",
    "dominant_work_mode",
]

ALL_FEATURE_COLUMNS: List[str] = NUMERIC_FEATURES + CATEGORICAL_FEATURES

# Fallback macroeconomic benchmarks (World Bank 2024-2026 data)
COUNTRY_MACRO_BENCHMARKS: Dict[str, Dict[str, float]] = {
    "SG": {
        "gdp_per_capita_usd": 88400.0,
        "corporate_tax_rate": 17.0,
        "ease_of_business_score": 86.2,
        "talent_availability_score": 90.0,
        "regulatory_predictability_score": 95.0,
    },
    "AE": {
        "gdp_per_capita_usd": 53700.0,
        "corporate_tax_rate": 9.0,
        "ease_of_business_score": 80.5,
        "talent_availability_score": 82.0,
        "regulatory_predictability_score": 88.0,
    },
    "DE": {
        "gdp_per_capita_usd": 52800.0,
        "corporate_tax_rate": 30.0,
        "ease_of_business_score": 79.7,
        "talent_availability_score": 88.0,
        "regulatory_predictability_score": 92.0,
    },
}

# Training Configuration
RANDOM_SEED = 42
TEST_SPLIT_SIZE = 0.20
CV_FOLDS = 5
MODEL_VERSION = "1.0.0"
TARGET_NAME = "readiness_score"
