# ARGUS AI: live demo guide

This guide covers only features verified on 12 December 2026 (backend test suite, a run against the real Supabase database that was rolled back, and a browser walk-through). Every "Expected" value below was measured with the sample scenario in section 3. Values that come from live data (World Bank, ECB exchange rates, OpenStreetMap) can shift slightly between days.

---

## 1. Before the demo (day before)

| Check | How | Pass condition |
|---|---|---|
| Backend settings | `backend/.env` contains `DATABASE_URL`, `SUPABASE_URL`, `GEMINI_API_KEY` | Values present (never show this file on screen) |
| Frontend settings | `front_end/.env` contains `VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY` | Values present |
| Sign-in account | Log in once at http://localhost:5173 | Lands on Home |
| Gemini quota | Ask the AI Advisor one question | Answer text with `[1]`-style citations. If the note says "AI synthesis unavailable", see section 6 |
| Regulatory index | Open **Regulations** and switch between the three countries | Header shows 39 (Singapore), 8 (UAE) and 925 (Germany) indexed passages |
| Map | **Competitors** → Germany → Munich → Search | Pins and a list appear |

## 2. Start-up (demo day)

From the repository root in a terminal:

```
dev.cmd
```

This opens the backend (port 8001) and frontend (port 5173) in their own windows and reports their health. To check without starting anything: `.\scripts\dev.ps1 -Check`. Open http://localhost:5173 and sign in.

Pre-demo checklist, 10 minutes before:

1. `.\scripts\dev.ps1 -Check` reports both servers healthy and the database ready.
2. Sign in; close other browser tabs; set zoom to 100 %.
3. Ask the AI Advisor one warm-up question (this loads the language model so the first live answer is fast).
4. Run one competitor search (this warms the map cache).
5. Have the backup material from section 6 open in a second window.

## 3. Sample scenario (fictional company: label it as a sample)

**Nirvana Tech (sample)** is an Indian B2B FinTech start-up with 35 staff. It is choosing where to open a development centre: Singapore, the UAE or Germany.

| Step | Field | Value |
|---|---|---|
| 1 Company profile | Company name | Nirvana Tech (sample) |
| | Industry / Business model | FinTech / B2B |
| | Headquarters country | India |
| | Company size / Current employees | 11-50 employees / 35 |
| | Annual revenue (USD) | 1800000 |
| 2 Business documents | (optional) | Skip with **Continue** |
| 3 Target markets | Countries | Tick Singapore, United Arab Emirates, Germany |
| | Primary market / Timeline | Singapore / 6–12 months |
| | Objective | Open development centre |
| 4 Workforce | Role 1 | Software / IT, 3 people, Mid, Foreign hire (work pass): salary pre-fills to 7000; click **Add role** |
| | Role 2 | Sales, 1 person, Mid, Local hire: salary pre-fills to 6250; click **Add role** |
| | Physical goods | No |
| 5 Budget | Home currency / Initial investment budget | USD / 500000 |

## 4. Demonstration sequence (about 20 minutes)

| # | Part | Minutes |
|---|---|---|
| 1 | Problem and plan inputs | 4 |
| 2 | Country comparison and ML estimate | 3 |
| 3 | Market intelligence and competitor map | 4 |
| 4 | Regulatory intelligence (RAG) | 3 |
| 5 | Workforce, costs and tax | 2 |
| 6 | Risk and Monte Carlo simulation | 2 |
| 7 | Report | 1 |
| 8 | Questions | — |

## 5. Click-by-click script

### Part 1: inputs

| Click | Page | Input | Expected result | Concept | Business value |
|---|---|---|---|---|---|
| **Start expansion** on Home | Expansion inputs | Section 3, steps 1–5 | "Step n of 5" advances; **Submit** on step 5 | Validated multi-step form; plan saved to Postgres per workspace | One structured brief replaces scattered spreadsheets |
| **Submit** | Confirmation | — | "Submitted", 4 staff in 2 roles, budget $500.0K, "Risk assessment generated for Singapore: 21.9 / 100 (low)" | Server-side persistence; ownership enforced per workspace | Saved and auditable |
| **Overview** | Overview | — | Singapore recommended; readiness Singapore 89, UAE 88, Germany 75; first-year cost $475.2K / $406.4K / $578.3K; corporate tax 17% / 9% / 30% | Weighted six-pillar rule score | Ranks the options at a glance |

Likely questions: *Where is the data stored?* In Supabase Postgres, with row-level security enabled on all 16 tables. *Can another user see this plan?* No: tested, another workspace gets 404 on every plan route.

### Part 2: comparison

| Click | Page | Expected | Concept |
|---|---|---|---|
| Analysis → **Country comparison** | Country comparison | ML estimate 88.5 (Δ −0.5), 88.3 (Δ +0.3), 76.5 (Δ +1.5); GDP, GDP per capita, population and inflation with their World Bank year (e.g. Singapore GDP $603.87 Billion, 2025) | A gradient-boosted surrogate model reproduces the rule score from the plan's inputs; World Bank indicators are annual figures fetched live |

Say plainly: **the ML model is trained on synthetic profiles labelled by the rule engine** (R² 0.92 against those labels). It has not been validated against real expansion outcomes. The Δ column shows where the two methods disagree.

Likely question: *Is this real-time data?* No. World Bank indicators are annual; each one shows its year.

### Part 3: market and competitors

| Click | Page | Input | Expected | Concept |
|---|---|---|---|---|
| Analysis → **Market intelligence** | Market | — | Indicators with year and source | Public statistics, cached and dated |
| **Competitors**, country Germany | Competitors | City Munich, Industry FinTech, 4 km, OpenStreetMap | ~30 nearest industry matches (49 found), pins inside the map, source line "OpenStreetMap via Photon (fallback) · retrieved …" | Geocoding + OSM tag/name matching; density, clusters, distance bands |
| Click a list row | Same | — | Map opens a white popup: name, category, address, distance, source | — |
| **Compare Singapore, Dubai and Munich** | Same | — | Three-row table: 45+ / 39 / 49+ businesses, density, clusters | Same search repeated per city |

Say: these are real mapped businesses from OpenStreetMap, **not a complete market census**. Coverage depends on what volunteers have mapped. "Fallback" means the primary Overpass service was unavailable and the Photon service answered instead.

### Part 4: regulatory intelligence

| Click | Input | Expected | Concept |
|---|---|---|---|
| **Regulations** → Germany | "What is the minimum share capital of a GmbH?" | "…no less than 25,000 euros [n]", with the GmbHG section cited | Retrieval-augmented generation: MiniLM embeddings in ChromaDB, Gemini answers only from the retrieved excerpts |
| **AI Advisor** (top right) | "What is the corporate income tax rate in Germany?" | 15% for periods up to 2027, then 14% (2028), 13%, 12%, 11%, 10% from 2032, citing Corporate Income Tax Act § 23 | Citations are checked against the excerpts actually supplied |
| AI Advisor | "Why did this country get this score?" | Score /100 with each pillar's contribution | Explanation comes from the scoring engine, not the language model |

Coverage to state: Singapore 3 documents, UAE 3, Germany 6, all from official sources. Questions outside them are answered "not covered".

### Part 5: workforce, costs, tax

| Click | Expected |
|---|---|
| Analysis → **Workforce & visas** (Singapore) | 4 staff (1 local, 3 foreign), base payroll $27,250/mo, employer CPF $3,815/mo, Employment Pass threshold shown |
| Analysis → **Costs** | First-year total $475,219: setup $8.7K, workforce $382.4K, office $35.6K, tax provision $47.8K, passes $750; every line tagged as official fee, dataset estimate or model estimate |
| Pages → **Tax & finance** | 17%, partial exemption explained, start-up exemption condition (an individual holding ≥10%) |

Likely question: *Why is Germany 30%?* 15% corporate tax plus 5.5% solidarity surcharge on it, plus municipal trade tax (about 14%).

### Part 6: risk and simulation

Run **both pages for all three countries before opening the report**. The report compares only what has been run.

| Click | Expected (Singapore / UAE / Germany) |
|---|---|
| Pages → **Risk assessment**, choose each country, **Re-run assessment** | 21.9 / 26.1 / 29.0; 6 measured categories (World Bank governance, inflation, growth, FX volatility) + 2 rule-based, each with its source |
| Pages → **Cost simulation**, choose each country, **Run simulation** | P50 $503,115 / $430,342 / $613,354; within the $500K budget in 46.8% / 98.8% / 0.4% of runs |

Concept: 10,000 Monte Carlo iterations, fixed seed 42 (same inputs give the same result), FX volatility measured from ECB daily rates.

Likely question: *Why is P50 above the cost-page total?* Each cost line can rise by up to 30% but fall by only 10%, so the median sits above the base estimate.

### Part 7: report

Pages → **Reports** → **Generate PDF report**, then **Export CSV**. The PDF contains the target-country detail, a three-country comparison (World Bank figures, stored risk, simulation P50), an evidence summary and the official sources.

## 6. Backup plan

| If this fails | What the screen shows | What to do |
|---|---|---|
| Gemini (quota or outage) | Note: "AI synthesis unavailable … showing the most relevant official passages verbatim" | Continue: the cited passages are still real. Say the generated summary is unavailable; do not call it an AI answer. The primary model hit its free quota during testing and the fallback model answered. |
| OpenStreetMap services | "The competitor search service is not responding…" with **Retry**, or results marked "cached" with their retrieval date | Retry once. Otherwise show the cached result and point out its date. |
| Map tiles | "The map background could not be loaded" with **Retry** | Retry; the list and statistics still work |
| World Bank | Indicators missing on the comparison page | Mention that the report and risk page state what was unavailable |
| Exchange rates | Costs keep the last stored ECB rate, labelled with its date | — |
| Supabase / sign-in | Login error | Restart with `dev.cmd`; check the network |
| Whole app | — | Keep screenshots of each step from a rehearsal in a folder as last resort |

## 7. Limits to state if asked

- The ML model is a surrogate of the rule engine, trained on synthetic data; it is not validated on real outcomes.
- Competitor data is OpenStreetMap coverage, not a market census. Google Places is supported but not configured.
- Regulatory answers cover only the indexed documents (Singapore 3, UAE 3, Germany 6).
- Document upload extracted only `employee_count` from the short sample tried.
- Stored risk and simulation history is kept in the database but has no history screen.
- This is decision support, not legal or tax advice.
