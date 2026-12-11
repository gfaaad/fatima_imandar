# ARGUS AI — Business Expansion Regulatory Advisor

**ARGUS AI** is an intelligent, full-stack decision-support platform designed for startups and SMEs planning cross-border international expansion. The platform evaluates expansion viability across **Singapore (SG)**, the **United Arab Emirates (AE)**, and **Germany (DE)** by combining deterministic multi-criteria statutory scoring, a machine learning surrogate regression model, real-time macroeconomic indicators from the World Bank, live foreign exchange conversion, competitor geospatial intelligence, and a Retrieval-Augmented Generation (RAG) regulatory assistant.

---

## 1. System Architecture

```
                                  +-----------------------------------------------+
                                  |         React 19 + Vite 8 Frontend            |
                                  |   (TypeScript, Lucide Icons, Modular CSS)     |
                                  +-----------------------+-----------------------+
                                                          | HTTP REST (Port 8001)
                                                          v
                                  +-----------------------------------------------+
                                  |         FastAPI Versioned Backend (/api/v1)   |
                                  |      (Python 3.13, Pydantic V2, Uvicorn)      |
                                  +---+-------------------+-------------------+---+
                                      |                   |                   |
            +-------------------------+                   |                   +-------------------------+
            v                                             v                                             v
+-----------------------+             +-----------------------+                     +-----------------------+
|  Scikit-Learn ML      |             |  PostgreSQL /         |                     |  ChromaDB + MiniLM    |
|  Surrogate Regressor  |             |  Supabase Cloud DB    |                     |  Regulatory RAG       |
|  (HistGradientBoost)  |             |  (SQLAlchemy ORM)     |                     |  (Statutory Retrieval)|
+-----------------------+             +-----------------------+                     +-----------------------+
            |                                             |                                             |
            v                                             v                                             v
Continuous Sensitivity &                Persistent Profiles, Plans,                 Section-Aware Singapore
Multi-Factor Approximation              Workforce Headcount & Costs                 Guides & Official URLs
```

---

## 2. Directory Structure

```
D:\EDI_Ty\
├── backend/                        # FastAPI application root
│   ├── app/
│   │   ├── api/routes/             # Versioned REST API routers
│   │   │   ├── companies.py        # Company profile CRUD
│   │   │   ├── plans.py            # Expansion plan persistence
│   │   │   ├── workforce.py        # Staffing requirements
│   │   │   ├── economic.py         # World Bank macroeconomic API
│   │   │   ├── fx.py               # Live foreign exchange rates
│   │   │   ├── competitors.py      # OSM / Google Places search
│   │   │   ├── ml.py               # ML readiness prediction & audit
│   │   │   ├── regulatory.py       # Regulatory RAG semantic search
│   │   │   └── health.py           # Service diagnostics
│   │   ├── core/config.py          # App settings & environment loader
│   │   ├── db/session.py           # SQLAlchemy sessionmaker & pooler
│   │   ├── ml/                     # Scikit-learn ML pipeline
│   │   │   ├── config.py           # ML hyperparameters & features
│   │   │   ├── data_loader.py      # Discovery & audit for dataset/ & datasets/
│   │   │   ├── preprocessing.py    # ColumnTransformer pipeline
│   │   │   ├── target_builder.py   # Deterministic 6-pillar teacher
│   │   │   ├── train_model.py      # 5-fold CV & model selection
│   │   │   ├── predict.py          # Dual inference (ML + Teacher)
│   │   │   └── artifacts/          # Serialized .joblib and metadata
│   │   ├── models/                 # SQLAlchemy database entities
│   │   ├── schemas/                # Pydantic validation schemas
│   │   └── services/               # Economic, FX, RAG & ORM services
│   ├── requirements.txt            # Python dependencies
│   ├── tests/                      # 58 comprehensive unit & route tests
│   └── venv/                       # Virtual environment
├── front_end/                      # React + Vite application root
│   ├── src/
│   │   ├── components/             # Modular dashboard, comparison, wizard
│   │   ├── context/PlanContext.tsx # Central application state & API sync
│   │   ├── data/                   # Canonical benchmarks & fallback data
│   │   ├── services/               # apiService, scoringEngine, costCalculator
│   │   └── types/                  # TypeScript interface contracts
│   ├── package.json
│   └── vite.config.ts
├── RAG/                            # Statutory Knowledge Base & Vector Store
│   ├── chroma_db/                  # Local persistent Chroma vector store
│   ├── documents/                  # Official Singapore Regulatory Guide
│   ├── ingest.py                   # Parsing, chunking & embedding script
│   └── chat.py                     # Standalone CLI prototype
├── dataset/                        # Ingestion point for custom data files
└── datasets/                       # Empirical datasets (GII, WDI, Funding)
```

---

## 3. Prerequisites

- **Node.js**: `v18.0.0` or later (`v22.14.0` verified)
- **Python**: `3.11` to `3.13` (`3.13.9` verified)
- **Operating System**: Windows / Linux / macOS

---

## 4. Setup and Installation

### A. Backend Setup

1. Navigate to the backend directory and activate the virtual environment:
   ```powershell
   cd D:\EDI_Ty\backend
   .\venv\Scripts\activate
   ```
2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   pip install chromadb sentence-transformers
   ```
3. Configure environment variables in `backend/.env`:
   ```ini
   PROJECT_NAME="ARGUS AI Business Expansion Advisor API"
   VERSION="1.0.0"
   API_V1_STR="/api/v1"
   DATABASE_URL="postgresql+psycopg2://<user>:<password>@<host>:5432/postgres"
   ALLOWED_ORIGINS=["http://localhost:5173", "http://127.0.0.1:5173"]
   ```

### B. Frontend Setup

1. Navigate to the frontend directory:
   ```powershell
   cd D:\EDI_Ty\front_end
   npm install
   ```
2. Configure frontend environment variables in `front_end/.env`:
   ```ini
   VITE_API_BASE_URL="http://127.0.0.1:8001"
   ```

---

## 5. Running the Application

### One command (Windows)
From the project folder, in Command Prompt or PowerShell:
```powershell
.\dev.cmd
```
This runs `scripts\dev.ps1`, which:
- starts the FastAPI backend with `backend\venv` on **127.0.0.1:8001** (with `--reload`) and Vite on **127.0.0.1:5173**, each in its own window so the logs stay visible;
- reuses a server that is already running instead of starting a duplicate;
- refuses to start (and names the process) if another program holds port 8001 or 5173. It never kills processes;
- waits for the servers, then reports **liveness**, **database readiness** and the frontend URL.

| Command | What it does |
|---|---|
| `.\dev.cmd` | Start (or reuse) backend + frontend |
| `.\dev.cmd -Backend` / `.\dev.cmd -Frontend` | Start only one of them |
| `.\dev.cmd -Check` | Start nothing; report what is running and healthy |

Exit code: `0` ready, `1` a server failed to start (or a port is taken), `2` backend up but the database is not ready.
Stop the servers by closing their windows (or Ctrl+C in them).

### Health endpoints
| Endpoint | Meaning |
|---|---|
| `GET /api/v1/health` (also `/health`) | **Liveness**: the API process is up. No database access. |
| `GET /api/v1/health/database` (also `/health/database`) | **Readiness**: database reachable and schema current. `503` with `database: disconnected / not_configured` or `status: migration_pending` otherwise. |

Neither response contains credentials, hostnames or connection strings.

The frontend tells failures apart:
- **"Cannot reach the ARGUS backend"**: no HTTP response at all (server not running, wrong `VITE_API_BASE_URL`, or a CORS rejection).
- **"Database unavailable"**: the backend answered `503 database_unavailable` because it could not reach PostgreSQL.

Both banners re-check every 10 s and clear themselves on recovery. The backend URL is configured in one place: `VITE_API_BASE_URL` in `front_end/.env`, read by `front_end/src/config/api.ts`.

### Manual start (any OS)
```powershell
cd backend
.\venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```
```powershell
cd front_end
npm run dev
```
- Web application: [http://127.0.0.1:5173/](http://127.0.0.1:5173/)
- API docs: [http://127.0.0.1:8001/docs](http://127.0.0.1:8001/docs)

---

## 6. Machine Learning Pipeline

### Dual Scoring Architecture
ARGUS provides both an exact deterministic score and an ML-predicted surrogate score:
1. **Rule-Based Readiness Score (Teacher)**:
   $$\text{Score} = \min(100, \text{Market} + \text{Labour} + \text{Cost} + \text{Regulatory} + \text{Risk} + \text{Infrastructure})$$
2. **ML Surrogate Score (Student)**:
   A `HistGradientBoostingRegressor` trained on 15 firmographic and macroeconomic features, learning the non-linear interaction surfaces of the rule-based teacher.

### Retraining & Evaluation Command
```powershell
cd D:\EDI_Ty\backend
.\venv\Scripts\python -m app.ml.train_model
```
- **Evaluated Test Set Performance (N=360 held-out samples)**:
  - **MAE**: `1.0788 pts` (vs. Baseline Dummy `4.0281 pts`)
  - **RMSE**: `1.4141 pts` (vs. Baseline Dummy `5.1521 pts`)
  - **$R^2$**: `0.9237` (92.4% variance explained)
  - **5-Fold Cross-Validation RMSE**: `1.5006 pts`
- Artifacts generated:
  - `backend/app/ml/artifacts/argus_readiness_model.joblib`
  - `backend/app/ml/artifacts/model_metadata.json`
  - `backend/app/ml/reports/evaluation_report.md`

---

## 7. Retrieval-Augmented Generation (RAG) System

- **Vector Store**: Local persistent ChromaDB (`RAG/chroma_db`).
- **Embedding Model**: `sentence-transformers/all-MiniLM-L6-v2` (384-dimensional dense vectors).
- **Primary Corpus**: Curated Singapore Statutory Guide (`RAG/documents/Singapore_Regulatory_Guide.txt`) containing official ACRA, IRAS, MOM, and PDPC guidelines across 23 chapters.
- **Query Modes**:
  - **Full Mode (LLM)**: When `GEMINI_API_KEY` is configured, synthesizes grounded responses citing sections.
  - **Context Mode (Local Extractive)**: Operates 100% locally with zero external API calls, extracting high-similarity statutory chunks with source URLs.
- **Re-indexing Command**:
  ```powershell
  cd D:\EDI_Ty\RAG
  python ingest.py
  ```

---

## 8. Automated Testing

### Backend Test Suite (58 Tests)
```powershell
cd D:\EDI_Ty\backend
.\venv\Scripts\python -m pytest tests/ -v
```
Covers:
- `test_companies.py`, `test_plans.py`, `test_workforce.py`: Database CRUD & cascades.
- `test_ml.py`, `test_ml_api.py`: Data leakage checks, schema conformity, ML predictions.
- `test_regulatory.py`: RAG semantic queries, citations, and coverage advisories.
- `test_economic.py`, `test_fx.py`: World Bank API and Frankfurter currency conversions.
- `test_competitors.py`: OpenStreetMap Overpass & Google Places searches.

### Frontend Quality Checks
```powershell
cd D:\EDI_Ty\front_end
npm run lint    # Oxlint static analysis
npm run build   # TypeScript compilation & Vite bundle packaging
```

---

## 9. Key API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Service status & version |
| `GET` | `/health/database` | Supabase / PostgreSQL connectivity check |
| `POST` | `/api/v1/ml/readiness-prediction` | Predict ML readiness score with explanation & warnings |
| `GET` | `/api/v1/ml/model-info` | Active model architecture, hyperparameters & metrics |
| `GET` | `/api/v1/ml/dataset-audit` | Audit scan results across `dataset/` and `datasets/` |
| `POST` | `/api/v1/regulatory/query` | RAG vector similarity search & statutory guidance |
| `GET` | `/api/v1/economic/compare` | Multi-country World Bank economic indicator benchmarks |
| `POST` | `/api/v1/fx/convert` | Foreign exchange rate conversion |
| `GET` | `/api/v1/competitors/search` | Geospatial competitor discovery via OpenStreetMap |

---

## 10. Demonstration Sequence for Project Guide

To present the working prototype to your project evaluator:

1. **Start the Systems**: Launch backend (`port 8001`) and frontend (`port 5173`).
2. **Access Landing Page**: Open `http://127.0.0.1:5173/` and review the strategic mission overview.
3. **Company Onboarding**: Click **Launch Advisor** to review the company profile (e.g. *NexusTech Analytics*, FinTech B2B, $80,000 budget).
4. **Side-by-Side Country Comparison**:
   - Navigate to **Comparison** view.
   - Point out the **Dual Scoring Architecture**: Observe the **Rule-Based Readiness Score** (Singapore: ~86/100, UAE: ~85/100, Germany: ~75/100) alongside the live **ML Predicted Readiness Score** (Singapore: 86.2/100, $\Delta +0.2$ pts).
   - Show the live **World Bank Indicators** (GDP, Population, Corporate Tax).
5. **Explainability & Methodological Disclosure**:
   - Point to the model badge: `HistGradientBoostingRegressor v1.0.0`.
   - Explain the surrogate design: The ML model approximates the deterministic 6-pillar engine to enable continuous factor sensitivity without manual matrix re-computation.
6. **Regulatory RAG Assistant**:
   - Open the **AI Assistant Drawer** (floating button or navigation).
   - Ask: `"What is Singapore's corporate tax rate?"`
   - Observe the grounded answer citing **Chapter 10: Corporate Taxation**, the 17% statutory rate, startup tax exemption thresholds, and the official IRAS source URL.
   - Ask an unsupported country inquiry: `"What are Germany's commercial registration rules?"`
   - Observe the explicit coverage disclaimer stating that direct RAG indexing is specialized for Singapore while German guides are under development.
7. **Workforce & Budget Calculation**: Navigate to **Costs** and **Labour** tabs to review currency conversion into INR/USD and visa quotas.

---

## 11. Known Limitations & Academic Disclaimers

1. **Surrogate ML Target Strategy**: The current ML regressor approximates ARGUS's deterministic multi-criteria scoring formulation. It is not an empirical statistical model of startup commercial survival or profitability.
2. **RAG Jurisdiction Coverage**: Deep statutory guide chunking is currently populated for Singapore (`Singapore_Regulatory_Guide.txt`). UAE and Germany rely on baseline knowledge benchmarks.
3. **Legal Disclaimer**: ARGUS outputs are for academic and strategic planning purposes only and do not constitute formal legal, corporate tax, or immigration advice.
