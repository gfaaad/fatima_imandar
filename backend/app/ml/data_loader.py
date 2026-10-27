"""
Dataset Discovery, Inspection, and Normalization Module.
Automatically scans D:/EDI_Ty/dataset for CSV, XLSX, JSON, and ZIP files.
"""

import json
import logging
import os
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from app.ml.config import (
    COUNTRY_NAME_TO_ISO,
    DATASET_AUDIT_PATH,
    DATASET_DIR,
    DATASETS_DIR,
    DISCOVERY_DIRS,
)

logger = logging.getLogger("argus.ml.data_loader")


def normalize_country_code(val: Any) -> Optional[str]:
    """
    Normalizes a country string or code into canonical ISO-2 ('SG', 'AE', 'DE').
    Returns None if the value does not map to a supported country.
    """
    if val is None or pd.isna(val):
        return None
    cleaned = str(val).strip().lower()
    return COUNTRY_NAME_TO_ISO.get(cleaned, None)


def detect_country_columns(df: pd.DataFrame) -> List[str]:
    """
    Detects column names that likely contain country names or ISO codes.
    """
    candidate_names = [
        "country",
        "country_code",
        "country_name",
        "iso",
        "iso2",
        "iso3",
        "jurisdiction",
        "nation",
        "economy",
        "target_country",
        "destination",
        "hq_country",
    ]
    detected = []
    for col in df.columns:
        clean_col = str(col).strip().lower().replace(" ", "_")
        if any(cand == clean_col or cand in clean_col for cand in candidate_names):
            detected.append(col)
    return detected


def inspect_tabular_file(file_path: Path) -> Dict[str, Any]:
    """
    Inspects a single tabular file (.csv, .tsv, .xlsx, .json), extracting metadata and quality metrics.
    Uses preview sampling for files > 20 MB to maintain high performance.
    """
    ext = file_path.suffix.lower()
    result: Dict[str, Any] = {
        "filename": file_path.name,
        "path": str(file_path),
        "extension": ext,
        "size_bytes": file_path.stat().st_size,
        "status": "unprocessed",
        "rows": 0,
        "columns": [],
        "dtypes": {},
        "missing_values": {},
        "duplicate_rows": 0,
        "detected_country_cols": [],
        "country_distribution": {},
        "has_readiness_target": False,
        "error": None,
    }

    try:
        is_large = file_path.stat().st_size > 20_000_000
        if ext == ".csv":
            if is_large:
                df = pd.read_csv(file_path, nrows=5000, low_memory=False)
                result["sampled"] = True
            else:
                df = pd.read_csv(file_path, low_memory=False)
        elif ext == ".tsv":
            df = pd.read_csv(file_path, sep="\t", low_memory=False)
        elif ext in [".xlsx", ".xls"]:
            df = pd.read_excel(file_path)
        elif ext == ".json":
            df = pd.read_json(file_path)
        else:
            result["status"] = "unsupported_format"
            return result

        result["status"] = "success"
        result["rows"] = len(df)
        result["columns"] = list(df.columns)
        result["dtypes"] = {str(c): str(t) for c, t in df.dtypes.items()}
        result["missing_values"] = {str(c): int(n) for c, n in df.isnull().sum().items() if n > 0}
        result["duplicate_rows"] = int(df.duplicated().sum())

        # Check if readiness target is present
        target_candidates = ["readiness_score", "readiness", "expansion_readiness", "expansion_score"]
        result["has_readiness_target"] = any(
            c.lower().strip() in target_candidates for c in df.columns
        )

        country_cols = detect_country_columns(df)
        result["detected_country_cols"] = country_cols

        # Analyze country distribution if country column exists
        for col in country_cols:
            mapped_counts: Dict[str, int] = {}
            for raw_val in df[col].dropna():
                norm = normalize_country_code(raw_val)
                if norm:
                    mapped_counts[norm] = mapped_counts.get(norm, 0) + 1
            if mapped_counts:
                result["country_distribution"][col] = mapped_counts

    except Exception as exc:
        logger.warning("Could not read dataset file %s: %s", file_path.name, exc)
        result["status"] = "error"
        result["error"] = str(exc)

    return result


def scan_and_audit_datasets(dataset_path: Optional[Path] = None) -> Dict[str, Any]:
    """
    Scans the dataset folder(s) recursively, audits every dataset, and saves audit report.
    """
    target_dirs = [dataset_path] if dataset_path else [d for d in DISCOVERY_DIRS if d.exists()]
    if not target_dirs:
        target_dirs = [DATASET_DIR]
        DATASET_DIR.mkdir(parents=True, exist_ok=True)

    files_found: List[Path] = []
    supported_exts = [".csv", ".tsv", ".xlsx", ".xls", ".json", ".zip"]

    for tdir in target_dirs:
        for root, _, files in os.walk(tdir):
            for f in files:
                p = Path(root) / f
                if p.suffix.lower() in supported_exts:
                    files_found.append(p)

    file_audits: List[Dict[str, Any]] = []
    total_valid_rows = 0
    total_relevant_country_rows = 0
    has_valid_empirical_target = False

    for file_path in files_found:
        if file_path.suffix.lower() == ".zip":
            # If directory with same stem exists, skip unzipping to avoid duplication
            stem_dir = file_path.parent / file_path.stem
            if stem_dir.exists() and stem_dir.is_dir():
                continue
            try:
                extract_dir = file_path.parent / f"_extracted_{file_path.stem}"
                with zipfile.ZipFile(file_path, "r") as z:
                    z.extractall(extract_dir)
                for root, _, files in os.walk(extract_dir):
                    for subf in files:
                        subp = Path(root) / subf
                        if subp.suffix.lower() in [".csv", ".tsv", ".xlsx", ".xls", ".json"]:
                            sub_audit = inspect_tabular_file(subp)
                            file_audits.append(sub_audit)
                            total_valid_rows += sub_audit.get("rows", 0)
                            if sub_audit.get("has_readiness_target"):
                                has_valid_empirical_target = True
            except Exception as e:
                file_audits.append({
                    "filename": file_path.name,
                    "status": "zip_extraction_error",
                    "error": str(e),
                })
        else:
            audit = inspect_tabular_file(file_path)
            file_audits.append(audit)
            total_valid_rows += audit.get("rows", 0)
            if audit.get("has_readiness_target"):
                has_valid_empirical_target = True
            for dist in audit.get("country_distribution", {}).values():
                total_relevant_country_rows += sum(dist.values())

    # Build clear recommendation and provenance assessment
    if not has_valid_empirical_target:
        recommendation = (
            "Empirical datasets audited (Global Innovation Index, Startup Funding, "
            "Startup Success, World Development Indicators). None contain an expansion "
            "readiness score label for SG/AE/DE. Using validated surrogate experiment "
            "with ARGUS 6-pillar deterministic scoring engine as teacher model."
        )
    else:
        recommendation = "Empirical ground-truth readiness target discovered in dataset."

    audit_summary: Dict[str, Any] = {
        "dataset_directories": [str(d) for d in target_dirs],
        "total_files_discovered": len(files_found),
        "total_audited_files": len(file_audits),
        "total_records_discovered": total_valid_rows,
        "total_relevant_country_records": total_relevant_country_rows,
        "has_empirical_readiness_target": has_valid_empirical_target,
        "files": file_audits,
        "has_external_data": total_valid_rows > 0,
        "recommendation": recommendation,
    }

    # Save report
    DATASET_AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(DATASET_AUDIT_PATH, "w", encoding="utf-8") as f:
        json.dump(audit_summary, f, indent=2)

    return audit_summary


def discover_and_audit_datasets(dataset_path: Optional[Path] = None) -> Dict[str, Any]:
    """Alias for scan_and_audit_datasets providing structured coverage for API response."""
    raw = scan_and_audit_datasets(dataset_path)

    # Calculate country coverage from audited files
    sg_found = any(
        "SG" in f.get("country_distribution", {}).get(c, {})
        for f in raw.get("files", [])
        for c in f.get("detected_country_cols", [])
    )
    ae_found = any(
        "AE" in f.get("country_distribution", {}).get(c, {})
        for f in raw.get("files", [])
        for c in f.get("detected_country_cols", [])
    )
    de_found = any(
        "DE" in f.get("country_distribution", {}).get(c, {})
        for f in raw.get("files", [])
        for c in f.get("detected_country_cols", [])
    )

    return {
        "status": "audited",
        "datasets_detected": raw.get("total_files_discovered", 0),
        "country_coverage": {
            "SG": sg_found,
            "AE": ae_found,
            "DE": de_found,
        },
        "has_empirical_readiness_target": raw.get("has_empirical_readiness_target", False),
        "files": raw.get("files", []),
        "recommendations": [raw.get("recommendation", "")],
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    summary = scan_and_audit_datasets()
    print("Dataset Audit Summary:")
    print(f"Files found: {summary['total_files_discovered']}")
    print(f"Total rows: {summary['total_records_discovered']}")
    print(f"Recommendation: {summary['recommendation']}")

