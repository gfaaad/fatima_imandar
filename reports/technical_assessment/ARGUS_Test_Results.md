# ARGUS AI — Safety, Security, and Quality Testing Results

**Project:** ARGUS AI — Business Expansion Regulatory Advisor  
**Audit Workspace:** `D:\EDI_Ty`  
**Execution Timestamp:** 2026-10-27T19:37:00Z  
**Auditor:** Senior Software & Technical Safety Audit Specialist  

---

## 1. Executive Testing Summary

This document presents the verified outcomes of automated security, code quality, test suite execution, and vulnerability scanning performed directly against the ARGUS AI codebase. All checks were executed in non-destructive modes using local development test harnesses.

| Metric | Verified Value | Notes |
|---|---|---|
| **Backend Automated Tests** | **58 / 58 Passed (100%)** | Executed via pytest in 31.17s across 13 test suites |
| **Frontend Static Analysis** | **0 Errors, 1 Warning** | Analyzed 48 files across 104 rules using Oxlint |
| **Frontend Production Build** | **Successful (0 Errors)** | TypeScript compilation (`tsc -b`) and Vite production bundle |
| **Frontend Dependency Audit** | **2 High-Severity Vulnerabilities** | `source-map-js` (DoS) and `vite` (Windows path/cmd handling) |
| **Local RAG Semantic Retrieval** | **7 / 7 Queries Verified** | Evaluated against local ChromaDB (40 statutory chunks) |
| **ML Pipeline Verification** | **12 / 12 ML Tests Passed** | Schema conformity, leakage checks, sensitivity verified |
| **Isolated Database Testing** | **Verified Clean** | SQLite in-memory test database with foreign key enforcement |

---

## 2. Actual Security and Quality Testing Results Table

| Test Suite / Security Area | Actual Result | Command / Method | Limitations & Notes |
|---|---|---|---|
| **Frontend Unit Tests** | **Not Found / Not Configured** | Inspected `front_end/package.json` | No unit test runner (Vitest/Jest) or `*.test.tsx` files exist in frontend. |
| **Frontend Type-Check & Production Build** | **PASSED (0 Errors)** | `npm run build` (`tsc -b && vite build`) | Generated production bundle: `dist/index.html` (0.77 kB), `index.css` (46.95 kB), `index.js` (688.47 kB). Bundle warning for chunk > 500 kB. |
| **Frontend Lint & Static Analysis** | **PASSED (0 Errors, 1 Warning)** | `npm run lint` (`oxlint`) | 1 warning in [PlanContext.tsx:307](file:///d:/EDI_Ty/front_end/src/context/PlanContext.tsx#L307) (`usePlan` exported alongside provider; non-breaking for runtime). |
| **Backend Unit & Integration Tests** | **PASSED (58 passed, 0 failed)** | `python -m pytest backend/tests/ -v` | 58 tests executed in 31.17s. 7 non-fatal Pydantic V2 deprecation warnings (`json_schema_extra` recommended over `example`). |
| **ML Model Unit & Pipeline Tests** | **PASSED (12 passed)** | `pytest backend/tests/test_ml.py backend/tests/test_ml_api.py -v` | Data leakage prevention verified (`readiness_score` excluded from features); target schema conformity confirmed. |
| **RAG Regulatory Retrieval Tests** | **PASSED (3 passed)** | `pytest backend/tests/test_regulatory.py -v` | Evaluated Singapore semantic retrieval, citation grounding, and unsupported jurisdiction advisories. |
| **Standalone RAG Vector Benchmark** | **PASSED (7/7 questions)** | `python RAG/test_retrieval.py` | 7 standard legal questions verified with cosine distances 0.1745–0.4161 against 40 indexed chunks. |
| **API Input Validation & Schema Checks** | **PASSED (3 passed)** | `pytest backend/tests/test_validation.py -v` | Invalid UUIDs return HTTP 422; missing required company fields rejected; out-of-bounds workforce values blocked. |
| **Database-Backed CRUD Tests** | **PASSED (12 passed)** | `pytest backend/tests/test_companies.py test_plans.py test_workforce.py` | Tested on isolated in-memory SQLite database (`StaticPool`) with foreign key constraint verification and cascade deletion. |
| **Full Lifecycle Integration Flow** | **PASSED (1 passed)** | `pytest backend/tests/test_integration.py -v` | End-to-end simulation of company onboarding, plan creation, workforce staffing, and cascade cleanup. |
| **Frontend Dependency Vulnerability Scan** | **FAILED (2 High Vulnerabilities)** | `npm audit` in `front_end/` | 1. `source-map-js` (1.0.0–1.2.1): DoS via indexed offsets (GHSA-68fv-2mgg-jv7q).<br>2. `vite` (8.2.0–8.2.2): Windows command escaping & file access issues (GHSA-698v-4r3x-3vcv). Remediation: `npm audit fix`. |
| **Backend Dependency Vulnerability Scan** | **Not Tested / Blocked** | `python -m pip_audit` | `pip-audit` package is not installed in `backend/venv`. Manual review reveals pinned versions in `requirements.txt`. |
| **Environment Template Validation** | **PASSED** | Inspected `.env.example` across `backend`, `front_end`, `RAG` | All templates contain non-sensitive placeholder credentials; `.gitignore` blocks `.env` and `*.sqlite3` from Git commits. |
| **Deployment Configuration Validation** | **Not Found / Not Configured** | Inspected root directory | No Dockerfile, docker-compose.yml, or cloud manifest exists in the repository. |
| **Live Database Connectivity Endpoint** | **PASSED (Code Verified)** | Inspected `/health/database` handler in [health.py](file:///d:/EDI_Ty/backend/app/api/routes/health.py) | Safely pings database via `SELECT 1` without credentials exposure. Returns HTTP 503 when DATABASE_URL is not configured. |
| **Live ML Dual Prediction Endpoint** | **PASSED** | `pytest backend/tests/test_ml_api.py::test_predict_ml_readiness_success` | Dual prediction returns both deterministic score (86.0) and surrogate ML score (86.2) with explanation and warnings. |
| **Live RAG Statutory Retrieval** | **PASSED** | `pytest backend/tests/test_regulatory.py::test_query_regulatory_singapore` | Semantic vector search returns top-k chunks with official government URLs (ACRA, IRAS, MOM, PDPC). |
| **Authentication & Role Authorization** | **Not Found / Open Access** | Inspected FastAPI route decorators | No authentication middleware or JWT verification is implemented. API endpoints are publicly accessible without tokens. |
| **HTTPS / Transport Encryption** | **Not Configured (Local Dev)** | Inspected FastAPI & Vite configs | Runs over unencrypted HTTP in local environment (`http://127.0.0.1:8001`, `http://localhost:5173`). Requires reverse proxy for TLS. |
| **Performance Benchmark Execution** | **PASSED (950 Evaluations)** | `python backend/app/benchmark_audit.py` | 950 local evaluations executed in 5.49s. Zero network calls, 173.03 ops/sec aggregate throughput, peak RSS 601.83 MB. |

---

## 3. Detailed Vulnerability and Quality Findings

### Finding SEC-01: Absence of Authentication and Tenant Isolation
- **Classification:** High Risk
- **Location:** [backend/app/api/routes/](file:///d:/EDI_Ty/backend/app/api/routes/)
- **Description:** All REST endpoints under `/api/v1/companies`, `/api/v1/plans`, `/api/v1/workforce`, and `/api/v1/ml` accept requests without user authentication. Any client can create, read, update, or delete records if a valid UUID is provided.
- **Evidence:** Inspection of route handlers confirms no `Depends(get_current_user)` or security scheme in [main.py](file:///d:/EDI_Ty/backend/app/main.py).
- **Remediation:** Implement Supabase Auth (JWT bearer token verification) in FastAPI dependency injection to enforce user and company tenant isolation.

### Finding SEC-02: High-Severity Frontend Dependency Vulnerabilities
- **Classification:** Medium-High Risk
- **Location:** `front_end/package-lock.json`
- **Description:** `npm audit` reported two high-severity vulnerabilities in development/build dependencies:
  1. `source-map-js` (GHSA-68fv-2mgg-jv7q): Allows event-loop denial of service through indexed source-map section offsets.
  2. `vite` (GHSA-698v-4r3x-3vcv, GHSA-r825-w8mm-5pxw, GHSA-587h-7wmj-h5pm): Command argument misinterpretation on Windows in development server mode.
- **Remediation:** Run `npm audit fix` or upgrade `vite` to `>=8.2.3` and update transitive dependencies.

### Finding SEC-03: Model Deserialization via Joblib
- **Classification:** Medium Risk
- **Location:** [backend/app/ml/model_registry.py](file:///d:/EDI_Ty/backend/app/ml/model_registry.py)
- **Description:** The ML surrogate pipeline loads `argus_readiness_model.joblib` via `joblib.load()`. Joblib relies on Python's `pickle` format, which executes arbitrary bytecode upon deserialization.
- **Evidence:** `joblib.load(MODEL_ARTIFACT_PATH)` is used directly without cryptographic hash validation (e.g., SHA-256).
- **Remediation:** Compute and verify a SHA-256 checksum of `argus_readiness_model.joblib` before deserialization, or migrate model serialization to ONNX format.

### Finding SEC-04: Lack of Inbound API Rate Limiting
- **Classification:** Medium Risk
- **Location:** [backend/app/main.py](file:///d:/EDI_Ty/backend/app/main.py)
- **Description:** The FastAPI application does not implement rate limiting middleware (such as `slowapi`). While external API services (World Bank, Frankfurter) have internal TTL caching, internal computation endpoints (`/api/v1/regulatory/query` and `/api/v1/ml/readiness-prediction`) could be subject to resource exhaustion if bombarded with concurrent requests.
- **Remediation:** Integrate `slowapi` or Redis-backed rate limiting on compute-intensive ML and RAG endpoints (e.g., 60 requests/minute per IP).

---

## 4. Verification Commands and Reproducibility

To re-run all verified security and quality checks in your local environment:

```powershell
# 1. Backend Automated Test Suite (58 tests)
cd D:\EDI_Ty\backend
.\venv\Scripts\python -m pytest tests/ -v

# 2. Frontend Lint & Static Analysis
cd D:\EDI_Ty\front_end
npm run lint

# 3. Frontend Type-Check and Bundle Build
cd D:\EDI_Ty\front_end
npm run build

# 4. Frontend Dependency Vulnerability Audit
cd D:\EDI_Ty\front_end
npm audit

# 5. Local Statutory Vector Retrieval Verification
cd D:\EDI_Ty\RAG
..\backend\venv\Scripts\python test_retrieval.py

# 6. Full Performance & Efficiency Benchmark
cd D:\EDI_Ty
.\backend\venv\Scripts\python backend/app/benchmark_audit.py
```
