# ARGUS Machine Learning Readiness Score Pipeline

This directory contains the complete Machine Learning (ML) readiness scoring pipeline for the **ARGUS AI — Business Expansion Regulatory Advisor**.

---

## 1. Architecture Overview

ARGUS provides an ML-assisted expansion readiness score $(0 - 100)$ predicting regulatory feasibility and business expansion alignment for **Singapore (SG)**, **United Arab Emirates (AE)**, and **Germany (DE)**.

### Surrogate-Learning Teacher Strategy
Because public datasets (e.g., Kaggle, World Bank, OECD) provide macroeconomic and firmographic indicators but **do not contain an empirical ground-truth label called `readiness_score`**, ARGUS uses a **documented surrogate-learning framework**:
1. **Teacher**: ARGUS's 6-pillar deterministic regulatory scoring engine (`scoringEngine.ts` / `target_builder.py`) calculates rule-based regulatory alignment across Market Fit (20%), Cost Feasibility (25%), Labor Compliance (25%), Regulatory Predictability (15%), Risk Mitigation (5%), and Infrastructure (10%).
2. **Student**: A supervised non-linear regression model (champion: `HistGradientBoostingRegressor`) learns the multi-attribute continuous manifold and non-linear interactions across startup attributes and destination macroeconomic benchmarks.
3. **Disclosure**: The model prediction is explicitly identified as a **surrogate approximation** in all API responses, frontend views, and logs. It does not represent an empirical statistical guarantee of commercial startup profitability or venture survival.

---

## 2. Directory Structure

```
backend/app/ml/
├── artifacts/
│   ├── argus_readiness_model.joblib   # Trained champion pipeline (Preprocessor + Regressor)
│   └── model_metadata.json            # Model parameters, feature lists, and training timestamp
├── derived_data/
│   └── surrogate_training_dataset.csv # Generated reproducible training cohort (1,800 records)
├── reports/
│   ├── dataset_audit.json             # Discovery report for files in D:\EDI_Ty\dataset
│   ├── evaluation_report.json         # MAE, RMSE, R2, and baseline comparison
│   └── evaluation_report.md           # Markdown formatted evaluation report
├── config.py                          # Feature lists, country mappings, and macro benchmarks
├── data_loader.py                     # Recursive dataset scanner (CSV, XLSX, JSON, ZIP)
├── data_validation.py                 # Profile input validation and data leakage detection
├── feature_engineering.py             # Feature extraction and synthetic cohort generation
├── target_builder.py                  # Faithful Python implementation of ARGUS 6-pillar teacher
├── preprocessing.py                   # Leakage-free ColumnTransformer & Pipeline
├── train_model.py                     # 5-fold cross-validation, baseline comparison, model selection
├── evaluate_model.py                  # Evaluation metrics calculation (MAE, RMSE, R2)
├── predict.py                         # Single-instance prediction and explainability tokens
├── model_registry.py                  # In-memory artifact caching and verification
├── schemas.py                         # Pydantic request/response schemas
└── README.md                          # Pipeline documentation
```

---

## 3. Dataset Placement & Discovery

Place external Kaggle or World Bank datasets (e.g. World Bank Doing Business, Global Innovation Index, corporate tax tables) in:
```
D:\EDI_Ty\dataset\
```
Supported formats: `.csv`, `.xlsx`, `.xls`, `.json`, `.zip`.

To run an automated audit of all discovered datasets:
```powershell
cd D:\EDI_Ty\backend
& ".\venv\Scripts\python.exe" -m app.ml.data_loader
```
The audit automatically inspects column headers, row counts, missing value rates, duplicate rows, and maps country names to canonical ISO codes (`SG`, `AE`, `DE`).

---

## 4. Training & Model Selection

To regenerate training data, run 5-fold cross validation across candidate models (`DummyRegressor`, `RandomForestRegressor`, `HistGradientBoostingRegressor`), evaluate on held-out test data, and serialize the champion:

```powershell
cd D:\EDI_Ty\backend
& ".\venv\Scripts\python.exe" -m app.ml.train_model
```

### Empirical Results (from test run):
- **Dummy Baseline (Mean)**: RMSE: $5.1228$, $R^2: -0.0003$
- **Candidate 1 (RandomForest)**: CV RMSE: $1.6574$
- **Candidate 2 (HistGradientBoosting)**: CV RMSE: $1.5006$
- **Champion Selected**: `HistGradientBoostingRegressor`
  - **Test $R^2$**: $0.9237$
  - **Test RMSE**: $1.4141$
  - **Test MAE**: $0.9786$

---

## 5. Running Inference via Python CLI

To test prediction for a startup profile:
```powershell
cd D:\EDI_Ty\backend
& ".\venv\Scripts\python.exe" -c "from app.ml.predict import predict_readiness; res = predict_readiness({'industry':'FinTech', 'business_model':'B2B', 'current_employees':10, 'annual_revenue_usd':250000, 'expansion_budget_usd':60000, 'timeline_months':6}, 'SG'); print(res)"
```

---

## 6. FastAPI Backend Integration

Start the FastAPI application:
```powershell
cd D:\EDI_Ty\backend
& ".\venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

### API Endpoints:
- `POST /api/v1/ml/readiness-prediction`: Predict continuous score and return explainability breakdown.
- `GET /api/v1/ml/model-info`: Inspect active model metadata, feature names, and test metrics.
- `GET /api/v1/ml/dataset-audit`: Scan `D:\EDI_Ty\dataset\` and retrieve discovery audit.

#### Example Request:
```bash
curl -X POST http://127.0.0.1:8001/api/v1/ml/readiness-prediction \
  -H "Content-Type: application/json" \
  -d '{
    "country": "SG",
    "industry": "FinTech",
    "business_model": "B2B",
    "team_size": 10,
    "annual_revenue": 250000,
    "budget": 60000,
    "timeline_months": 6
  }'
```

---

## 7. Retraining after Adding New Datasets

When you add new CSV or XLSX files into `D:\EDI_Ty\dataset\`:
1. Re-run `python -m app.ml.data_loader` to audit the new columns and verify country mappings.
2. Re-run `python -m app.ml.train_model` to re-train the models with the enriched dataset.
3. The new champion pipeline is automatically serialized to `artifacts/argus_readiness_model.joblib` and reloaded by the API without downtime.
