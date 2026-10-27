# ARGUS AI — Actual Project Cost Assessment

**Project:** ARGUS AI — Business Expansion Regulatory Advisor  
**Audit Workspace:** `D:\EDI_Ty`  
**Execution Timestamp:** 2026-10-27T19:37:00Z  
**Auditor:** Senior Software & Technical Safety Audit Specialist  

---

## 1. Cost Verification Methodology and Evidentiary Boundaries

This cost assessment evaluates all architectural components, external service integrations, dependencies, and hosting mechanisms configured within the ARGUS AI repository.

> [!IMPORTANT]
> **Formal Financial Evidence Disclaimer:**  
> The repository contains technical configuration and service integrations but no independently verifiable billing records, paid invoices, cloud provider billing exports, or expenditure ledger. Total historical development and operational costs therefore cannot be established from repository evidence.

In accordance with strict academic audit standards:
- Open-source libraries running on local execution environments are classified with verified $0.00 direct vendor expenditure.
- External providers that offer free-tier usage (e.g., Supabase Free Tier, Google Gemini Developer API) are classified as "Configured provider; expenditure unknown" unless a zero-cost tier is explicitly configured without a billing account.
- No developer labour hours, cloud hosting fees, or dataset subscription charges have been fabricated.

---

## 2. Actual Project Cost Assessment Table

| Component | Actual Implementation / Provider | Verified Cost Evidence | Cost Status | Next Action |
|---|---|---|---|---|
| **Frontend Hosting** | React 19 + Vite 8 local static dev server (`http://localhost:5173`) | No hosting invoices found in repository. Served locally via Node.js v22.14.0. | **No expenditure evidence found** | Retain local hosting for academic demonstration; evaluate Vercel or Cloudflare Pages free tier for cloud staging. |
| **Backend Hosting** | FastAPI + Uvicorn local ASGI server (`http://127.0.0.1:8001`) | No cloud compute bills found in repository. Executed locally via Python 3.13 venv. | **No expenditure evidence found** | Retain local Uvicorn execution; consider Render, Fly.io, or Railway container instances for cloud deployment. |
| **Database & Persistence** | PostgreSQL / Supabase Cloud DB connection configured in [backend/.env.example](file:///d:/EDI_Ty/backend/.env.example) | Connection template references `db.[PROJECT-REF].supabase.co`. No billing ledger or plan tier found in project files. | **Configured provider; expenditure unknown** | Verify whether live Supabase instance operates within the Free Tier (500 MB storage, 2 active projects). |
| **Embedding Service** | Hugging Face `sentence-transformers/all-MiniLM-L6-v2` | Open-source model weights downloaded and executed 100% locally on CPU via PyTorch. | **Verified expenditure: $0.00** | Retain local CPU embedding. No remote embedding API (VoyageAI / OpenAI) charges incurred. |
| **AI Generation Provider** | Google Gemini API configured via `GEMINI_API_KEY` in [RAG/.env.example](file:///d:/EDI_Ty/RAG/.env.example) | Key configuration present; no billing statement or token ledger exists in repository. | **Configured provider; expenditure unknown** | Utilize Google AI Studio free-tier quotas (15 RPM / 1M TPM) for academic prototype demonstrations. |
| **ML Training & Inference** | Scikit-Learn `HistGradientBoostingRegressor` (Surrogate Student Model) | Trained locally on synthetic/empirical dataset using CPU. Serialized to `.joblib`. Zero external compute charges. | **Verified expenditure: $0.00** | Maintain local training pipeline (`python -m app.ml.train_model`). No GPU cluster or cloud training expenses needed. |
| **Optimization Service** | None (Deterministic multi-criteria statutory matrix formulated in TypeScript/Python) | No commercial solver (e.g., Gurobi, CPLEX) configured in dependency manifests. | **Not applicable** | Continue using ARGUS's custom deterministic 6-pillar formulation. No paid optimization license required. |
| **Monitoring & Logging** | Python standard library `logging` module | Logs written to stdout/console. No third-party APM (Sentry, Datadog, New Relic) configured. | **Verified expenditure: $0.00** | For future production deployment, evaluate Sentry Developer free tier or Grafana Cloud free tier. |
| **Hosting & Deployment** | Local workstations (Windows 11 x86_64) | No domain registrations, SSL certificates, or VPS expenditures documented. | **No expenditure evidence found** | Academic evaluation operates locally at zero infrastructure hosting expense. |
| **Dataset Acquisition** | Public empirical datasets: World Bank (WDI), Global Innovation Index (WIPO), Kaggle Startup Funding | Datasets downloaded from open-access public repositories. No commercial data subscription fees. | **Verified expenditure: $0.00** | Ensure citation of World Bank and WIPO open data licenses in academic project bibliography. |
| **Developer Labour** | Academic capstone project development team | No internal timesheets, contractor billings, or salary expenditure ledgers in repository. | **No expenditure evidence found** | Document academic student developer effort in project submission report as non-monetized capstone labour. |
| **External Data APIs** | 1. OpenStreetMap Overpass API<br>2. Frankfurter ECB Exchange Rates<br>3. World Bank Indicators API<br>4. Google Places API (optional) | Overpass, Frankfurter, and World Bank are free public APIs ($0.00). Google Places is disabled by default in `.env.example`. | **Verified expenditure: $0.00** | Maintain OpenStreetMap and Frankfurter as default free providers. Prevent Google Places activation without billing limits. |

---

## 3. Projected Future Cloud Operational Cost Framework (Non-Verified Estimate)

To assist with academic planning and commercial feasibility evaluation, the following projection models the estimated monthly cost to transition ARGUS AI from local development to a production-grade cloud deployment.

> [!NOTE]
> This framework represents an **estimated projection** based on public vendor pricing as of October 2026. It does **not** represent historical project expenditure.

### Scenario A: Low-Volume Academic & Pilot Prototype (< 1,000 queries/month)

| Service | Recommended Provider & Tier | Projected Monthly Cost |
|---|---|---|
| Frontend Static Hosting | Cloudflare Pages / Vercel Hobby Tier | $0.00 |
| Backend API Compute | Render Free Web Service / Fly.io 1x Shared CPU | $0.00 – $7.00 |
| Cloud Database | Supabase Free Tier (500 MB PostgreSQL) | $0.00 |
| Vector Store & Embeddings | Local ChromaDB + all-MiniLM on container CPU | $0.00 |
| Generative AI Synthesis | Google Gemini 1.5 Flash Free Tier (AI Studio) | $0.00 |
| External Macro/FX Data | World Bank & Frankfurter Public APIs | $0.00 |
| Domain & SSL | Cloudflare Registrar (Custom domain) | ~$1.00 ($12/year) |
| **Total Estimated Monthly Cost** | | **$0.00 – $8.00 / month** |

### Scenario B: Commercial Production Deployment (10,000+ active expansion plans/month)

| Service | Recommended Provider & Tier | Projected Monthly Cost |
|---|---|---|
| Frontend CDN Hosting | Cloudflare Pages Pro / AWS CloudFront | $20.00 |
| Backend Container Cluster | AWS ECS Fargate or DigitalOcean App Platform (2x 2 vCPU, 4GB RAM) | $48.00 – $80.00 |
| Managed Database | Supabase Pro Tier (8 GB DB, daily backups, dedicated compute) | $25.00 |
| Vector Database | Managed Pinecone Serverless or pgvector on Supabase Pro | $15.00 – $30.00 |
| LLM API Tokens | Gemini 1.5 Pro / Flash paid API (~10M tokens/month) | $15.00 – $35.00 |
| Commercial Places API | Google Places API (1,000 paid lookups/month beyond free credit) | $20.00 – $40.00 |
| APM & Observability | Sentry Team Tier + BetterStack Logtail | $26.00 |
| **Total Estimated Monthly Cost** | | **$144.00 – $231.00 / month** |
