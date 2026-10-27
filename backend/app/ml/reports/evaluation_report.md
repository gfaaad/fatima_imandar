# ARGUS ML Readiness Score Model — Evaluation Report

**Model Version:** 1.0.0  
**Training Date:** 2026-10-25T21:01:20.164296Z  
**Champion Algorithm:** `HistGradientBoostingRegressor`  
**Target Strategy:** Surrogate Approximation of ARGUS Rule-Based Teacher  

---

## 1. Held-Out Test Set Metrics (N=360)

| Metric | Champion (`HistGradientBoostingRegressor`) | Baseline (Dummy Mean) | Net Improvement |
|---|---|---|---|
| **Mean Absolute Error (MAE)** | **1.0788** pts | 4.0281 pts | **-2.9493 pts** |
| **Root Mean Squared Error (RMSE)** | **1.4141** pts | 5.1521 pts | **-3.738 pts** |
| **Coefficient of Determination ($R^2$)** | **0.9237** | -0.0122 | **+0.936** |

*5-Fold Cross-Validation RMSE:* **1.5006 pts**

---

## 2. Multi-Candidate Model Comparison

| Algorithm | 5-Fold CV RMSE | Test MAE | Test RMSE | Test $R^2$ | Status |
|---|---|---|---|---|---|
| **DummyRegressor (Mean)** | — | 4.0281 | 5.1521 | -0.0122 | Baseline |
| **RandomForestRegressor** | 1.6574 | 1.2097 | 1.6567 | 0.8953 | Candidate |
| **HistGradientBoostingRegressor** | 1.5006 | 1.0788 | 1.4141 | 0.9237 | CHAMPION |

---

## 3. Top Feature Importances

| Rank | Feature | Importance Weight |
|---|---|---|
| 1 | `gdp_per_capita_usd` | 3.9595 |
| 2 | `expansion_budget_usd` | 2.2034 |
| 3 | `industry` | 1.0405 |
| 4 | `current_employees` | 0.8639 |
| 5 | `total_foreign_workers` | 0.733 |
| 6 | `total_local_workers` | 0.5107 |
| 7 | `weights_risk` | 0.1271 |
| 8 | `weights_cost` | 0.1267 |
| 9 | `annual_revenue_usd` | 0.0461 |
| 10 | `weights_regulatory` | 0.0459 |

---

## 4. Methodological Note & Scope of Prediction
> [!NOTE]
> The target readiness score was trained as a surrogate model approximating ARGUS's deterministic 6-pillar decision engine.
> It does not replace professional legal, financial, or immigration counsel. The model exhibits high predictive fidelity to the rule-based teacher while enabling instantaneous multi-dimensional scoring and continuous feature sensitivity.
