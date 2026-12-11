# ARGUS transformation: final implementation report

Last updated: 2026-12-11 · Branch: `feature/argus-transformation` (all changes uncommitted)

Status key: **Done** = implemented and verified by tests or a live call · **Built, not live** = code done, waiting on a manual step · **Partial** = works with stated limits · **Not done** = not implemented.

## Manual steps still required

1. ~~Apply `0002_platform.sql`~~ **Done** (applied and verified live).
2. ~~Enable Supabase Auth~~ **Done** (2026-12-11): `SUPABASE_URL` in `backend/.env`; `VITE_SUPABASE_URL` + publishable key in `front_end/.env`. Tokens are verified with the project's ES256 JWKS. The secret key is not used and must not be stored in the project.
   - Supabase Dashboard → Authentication → URL Configuration: set **Site URL** to `http://localhost:5173` and add `http://localhost:5173` and `http://127.0.0.1:5173` to **Redirect URLs** (confirmation and password-reset links).
3. **Claim existing data:** sign up in the app, put your e-mail in `backend/migrations/sql/0003_claim_legacy_data.sql`, then run it in Supabase → SQL Editor → New Query.
   - Until this is done, existing plans have no workspace.
   - Risk assessments, simulations, reports and documents still work for them, but are returned with `persisted: false` and are not stored.
4. Optional: install Tesseract plus `pytesseract` and `pdf2image` to enable OCR of scanned PDFs. Without them, scanned PDFs are reported as "no text layer; OCR unavailable"; nothing is guessed.

## Feature status

| Area | Status | Evidence / limits |
|---|---|---|
| Critical defects (Phase 1, detailed below) | Done | Tests + live checks |
| Supabase Auth, JWT, workspaces, roles Owner/Admin/Analyst/Viewer, RLS | Built, not live | 9 auth tests; RLS verified on local PG; needs step 2 |
| Audit trail | Done | Company/plan/workforce changes, risk runs, simulations, reports, document decisions |
| Notifications | Done | Only real events (regulatory changes); no generated filler |
| Guided 11-step workflow with save/resume | Done | `WorkflowStepper`; `current_step` / `workflow_state` saved via plan snapshot; loading a plan resumes its step; test |
| Navigation consolidation | Done | 11 workflow steps + 4 supporting views (was 14 flat tabs) |
| Market intelligence | Done | `MarketView` shows live World Bank indicators with period, actual/estimate status, trend, source link and retrieval time; the static mock view is removed |
| Multi-country RAG (SG / AE / DE) with Gemini and citations | Done | Live: SG 39 chunks; AE 8 chunks; DE 926 chunks from official sources; cited answers verified for DE minimum wage and UAE corporate tax |
| Regulatory change monitoring | Done | 14 official sources; hourly scheduler; SHA-256 hashing, stored versions, unified diff, optional AI summary (labelled), notifications to affected workspaces |
| Risk engine (8 categories) | Done | 6 measured (WGI ×4, macro, ECB FX volatility), 2 rule-based, each labelled; missing data is shown as "unavailable", never imputed; tests |
| Monte Carlo simulation | Done | Triangular per line + FX shock from measured ECB volatility; P10/P50/P90, histogram, variance-share sensitivity, P(within budget); seed reproducible; tests |
| Document intelligence | Done | PDF/DOCX/TXT with type checked from file content and a size limit; AI + pattern extraction; each field needs a verbatim quote found in the text, otherwise it is discarded; review-then-apply UI; audited |
| OCR | Partial | Code path present; OCR libraries are not installed here, and the UI says so |
| Reports (PDF/CSV) | Done | Server-generated from the saved plan + latest risk and simulation; stored with an audit event when a workspace exists; tests |
| Competitor intelligence | Done (Phase 1) | Live Overpass search + DBSCAN; truncated samples labelled as a lower bound |
| Explainable scoring: single spec, TS↔Python parity tests, SHAP | **Not done** | The ML endpoint returns primary drivers, but there is no shared spec or parity test between `scoringEngine.ts` and the Python model, and no SHAP. Next item to build. |
| Docker | Built, not verified | `backend/Dockerfile`, `front_end/Dockerfile` + nginx, `docker-compose.yml`; Docker is not installed on this machine, so the images were **not built** |
| CI | Built, not run | `.github/workflows/ci.yml` (pytest, tsc, oxlint, vitest, build, docker build); it runs on the first push |
| Structured logging, request IDs, rate limiting | Done | Phase 1 |

## Regulatory sources: live ingestion result (2026-12-11)

- **11 of 14 stored as baselines.** A baseline is not reported as a change.
- **3 blocked by bot protection,** recorded as errors and retried hourly:
  - MOM Employment Pass
  - FTA Corporate Tax
  - GTAI German tax system
- The DE minimum-wage translation on gesetze-im-internet still shows the 2022 rate (€12.00). The assistant's answer says the excerpt may be outdated and points to BMAS.

## Phase 1 — Foundation and critical defects

| Item | Status | Evidence |
|---|---|---|
| Consistent error contract `{detail, code, request_id}`, no internal error text in responses | Done | `core/errors.py`, ML, competitors, FX routes; tests |
| Request ID, access log, per-IP rate limit, restricted CORS | Done | `core/middleware.py`, `main.py` |
| Overpass non-JSON responses (were 500s) | Done | Live search: 25 results, analytics |
| Gemini: configurable models, retired 2.x replaced | Done | Live grounded answer with validated citations |
| RAG: cosine similarity fixed (was `1-d/2`), relevance threshold, keyword fallback fixed (it split the guide into one section), per-country corpus registry, `/regulatory/coverage` | Done | Live: off-topic query returns no passages; DE reports "not indexed" |
| Regulations page and assistant use the backend RAG (the local fake KB is deleted) | Done | `RegulationsView`, `AIAssistantDrawer` |
| XSS in map popups and external links | Done | `utils/safe.ts` + tests |
| PlanContext side effects inside state updaters; fire-and-forget sync that swallowed errors | Done | Debounced snapshot sync with `syncStatus` |
| Duplicate and non-atomic plan creation; `updatePlan` erasing objectives/countries | Done | `PUT /plans/{id}/snapshot` (transactional, idempotent) + 5 tests |
| Demo workforce injected into real plans; ₹5M budget invented | Done | `mapBackendPlanToExpansionPlan` + tests |
| Workforce salaries labelled INR/USD wrongly | Done | Schema and service fixes, test |
| Workforce details (languages, qualification) dropped | Done | `details` column (0002) |
| Company fields (revenue, employees, model, website) accepted then dropped; response invented defaults | Done | Company schema rewrite; columns in 0002 |
| N+1 lazy loads in plan list | Done | `schemas/expansion_plan.py` |
| ML: silent remapping of unknown industry; wrong weight keys in schema; `GET /dataset-audit` wrote files and leaked paths | Done | Validators, read-only GET + POST refresh |
| Hard-coded landing GDP, fake notifications, hard-coded user name, false "top destination" and "Administrator" labels | Done | Removed / replaced with real data |
| Duplicate countries in `/economic/compare`; `+` sign on level percentages | Done | Live check |
| Dead code: Topbar, Sidebar, local RAG KB | Done | Deleted |
| Competitor density on truncated samples flagged as a lower bound | Done | `geo_analytics.py` |

## Database, auth, access control

| Item | Status | Evidence |
|---|---|---|
| `0002_platform.sql`: additive, transactional, idempotent, RLS for 15 tables, rollback block | Done (live) | Applied in Supabase by the user 2026-12-11; verified: `alembic_version = 0002_platform`, 37 policies, health `schema_current` |
| `0003_claim_legacy_data.sql` | Built, not live | Verified locally: placeholder guard, idempotent |
| RLS behaviour (owner / viewer / outsider / anon; self-escalation blocked) | Done (local PG) | Local test run |
| Alembic history (0001 baseline, 0002 from the same SQL file) | Done | Upgrade, downgrade, upgrade on local PG |
| ORM matches migrated schema (15 tables) | Done | Column diff = 0 |
| Schema-version guard (503 + instructions; auto-recovers) | Done | Live against current Supabase |
| JWT verification (JWKS ES256/RS256 or HS256), audience/issuer/expiry; refuses production without auth | Done | `tests/test_auth.py` (9 tests) |
| Workspaces and roles Owner/Admin/Analyst/Viewer; 404 for other workspaces; user id never from body | Done | Same tests |
| Audit trail (company and plan create/update/delete with field diffs) | Done | Test |
| Notifications API (private per user) + bell UI | Done | Test; generated only by real regulatory changes |
| Frontend login / sign-up / reset, auth gate, JWT + workspace header, system banner, user menu | Done | Vitest |

## Startup commands

```
# Backend (Windows, from backend/)
./venv/Scripts/python -m pip install -r requirements-dev.txt
./venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8001

# Frontend (from front_end/)
npm install
npm run dev            # http://127.0.0.1:5173

# Refresh official regulatory sources and re-index (admin; also runs hourly)
curl -X POST "http://127.0.0.1:8001/api/v1/regulatory/sources/check?only_due=false"

# Docker (requires Docker; secrets stay in backend/.env)
docker compose up --build    # web http://localhost:8080, api http://localhost:8001
```

## Verification run (2026-12-11)

```
backend:  python -m pytest -q          → 85 passed (includes live Gemini/RAG tests in test_regulatory.py)
frontend: npm test                     → 22 passed
          npm run typecheck            → clean
          npx oxlint src               → 1 pre-existing warning (PlanContext fast-refresh)
          npm run build                → OK (bundle-size warning > 500 kB)
live:     /health healthy, schema 0002_platform; risk, simulation, CSV and PDF report, document preview, DE/AE RAG queries all returned 200
```
