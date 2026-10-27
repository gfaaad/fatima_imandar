# ARGUS Dataset Ingestion Directory

Place any external Kaggle or empirical datasets (.csv, .xlsx, .json, .zip) into this directory.

The ARGUS ML Data Ingestion pipeline (`backend/app/ml/data_loader.py`) automatically scans, parses, audits, and normalizes all tabular datasets placed here.

### Supported Destinations:
- Singapore (`SG` / `SGP`)
- United Arab Emirates (`AE` / `ARE`)
- Germany (`DE` / `DEU`)

### Compatible Kaggle Dataset Types:
1. **Startup Expansion / Funding Datasets**: Company size, funding rounds, industry, market outcomes.
2. **Global Ease of Doing Business / Regulatory Rankings**: Incorporation timelines, corporate tax rates, legal indices.
3. **World Bank / IMF Macroeconomic Indicators**: GDP growth, inflation, foreign direct investment, ICT readiness.

If this directory contains no external datasets, the ARGUS ML pipeline automatically initiates a **surrogate-learning experiment** using ARGUS's validated deterministic scoring engine as the baseline teacher model.
