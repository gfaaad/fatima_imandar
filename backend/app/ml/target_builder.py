"""
Target Variable Strategy and Surrogate Teacher Generator.
Faithfully mirrors the exact 6-pillar mathematical formulation of scoringEngine.ts
to train an ML approximation without random target synthesis.
"""

from typing import Any, Dict, Optional


def calculate_rule_based_teacher_score(
    profile: Dict[str, Any],
    target_country_code: str,
    weights: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    Computes the exact deterministic ARGUS Readiness Score (0-100)
    matching scoringEngine.ts. Used as the teacher target for surrogate regression.
    """
    country_code = target_country_code.upper()
    if country_code not in ["SG", "AE", "DE"]:
        country_code = "SG"

    norm_weights = weights or {
        "market": 20.0,
        "cost": 25.0,
        "labour": 25.0,
        "businessEnvironment": 10.0,
        "regulatory": 15.0,
        "risk": 5.0,
    }

    # Normalize weights so they sum to 100
    total_w = sum(norm_weights.values()) or 100.0
    w_market = (norm_weights.get("market", 20.0) / total_w) * 100.0
    w_cost = (norm_weights.get("cost", 25.0) / total_w) * 100.0
    w_labour = (norm_weights.get("labour", 25.0) / total_w) * 100.0
    w_biz = (norm_weights.get("businessEnvironment", 10.0) / total_w) * 100.0
    w_reg = (norm_weights.get("regulatory", 15.0) / total_w) * 100.0
    w_risk = (norm_weights.get("risk", 5.0) / total_w) * 100.0

    ind = profile.get("industry", "Software / SaaS")
    budget_usd = float(profile.get("expansion_budget_usd", 60000.0) or 60000.0)
    foreign_workers = int(profile.get("total_foreign_workers", 2) or 2)
    employees = int(profile.get("current_employees", 10) or 10)

    # ============================================================
    # 1. MARKET FIT (0 - 20)
    # ============================================================
    base_market = 15
    if ind in ["Software / SaaS", "SaaS", "AI / Software"]:
        base_market = 19 if country_code == "SG" else (17 if country_code == "AE" else 16)
    elif ind == "FinTech":
        base_market = 19 if country_code == "SG" else (18 if country_code == "AE" else 15)
    elif ind in ["E-commerce", "Retail"]:
        base_market = 19 if country_code == "AE" else (17 if country_code == "SG" else 16)
    elif ind in ["Manufacturing", "Logistics"]:
        base_market = 19 if country_code == "DE" else (17 if country_code == "AE" else 13)
    elif ind == "Healthcare":
        base_market = 18 if country_code in ["DE", "SG"] else 15
    elif ind == "Consulting / Professional Services":
        base_market = 18 if country_code in ["SG", "AE"] else 16
    else:
        base_market = 17 if country_code == "SG" else (16 if country_code == "AE" else 15)

    market_mult = w_market / 20.0
    market_fit = max(8, min(20, round(base_market * (0.7 + 0.3 * market_mult))))

    # ============================================================
    # 2. LABOUR FIT (0 - 20)
    # ============================================================
    base_labour = 16
    if country_code == "SG":
        base_labour = 15 if foreign_workers > 4 else 18
    elif country_code == "AE":
        base_labour = 18
    else:  # DE
        base_labour = 17 if ind in ["Software / SaaS", "AI / Software"] else 15

    labour_mult = w_labour / 25.0
    labour_fit = max(8, min(20, round(base_labour * (0.7 + 0.3 * labour_mult))))

    # ============================================================
    # 3. COST FIT (0 - 20)
    # ============================================================
    # Approximate 1st year cost baseline matching costCalculator.ts
    annual_salary_per_head = 45000.0 if country_code == "SG" else (36000.0 if country_code == "AE" else 52000.0)
    est_workforce_cost = max(1, foreign_workers + int(2 if profile.get("total_local_workers") is None else profile["total_local_workers"])) * annual_salary_per_head
    est_setup_ops = 28000.0 if country_code == "SG" else (24000.0 if country_code == "AE" else 32000.0)
    first_year_total_est = est_setup_ops + (est_workforce_cost * 0.4)  # amortized early-phase commitment

    base_cost = 15
    if budget_usd > 0 and first_year_total_est > 0:
        ratio = budget_usd / first_year_total_est
        if ratio >= 1.4:
            base_cost = 19
        elif ratio >= 1.1:
            base_cost = 17
        elif ratio >= 0.9:
            base_cost = 15
        elif ratio >= 0.7:
            base_cost = 12
        else:
            base_cost = 9
    else:
        base_cost = 17 if country_code == "AE" else (15 if country_code == "SG" else 13)

    cost_mult = w_cost / 25.0
    cost_fit = max(6, min(20, round(base_cost * (0.7 + 0.3 * cost_mult))))

    # ============================================================
    # 4. REGULATORY FIT (0 - 20)
    # ============================================================
    base_reg = 19 if country_code == "SG" else (18 if country_code == "AE" else 14)
    reg_mult = w_reg / 15.0
    reg_fit = max(8, min(20, round(base_reg * (0.7 + 0.3 * reg_mult))))

    # ============================================================
    # 5. RISK FIT (0 - 10)
    # ============================================================
    base_risk = 9 if country_code in ["SG", "DE"] else 8
    risk_mult = w_risk / 5.0
    risk_fit = max(5, min(10, round(base_risk * (0.7 + 0.3 * risk_mult))))

    # ============================================================
    # 6. INFRASTRUCTURE & BUSINESS ENVIRONMENT (0 - 10)
    # ============================================================
    base_infra = 9 if country_code in ["SG", "AE"] else 8
    infra_mult = w_biz / 10.0
    infra_fit = max(5, min(10, round(base_infra * (0.7 + 0.3 * infra_mult))))

    total_score = min(100, market_fit + labour_fit + cost_fit + reg_fit + risk_fit + infra_fit)

    return {
        "readiness_score": float(total_score),
        "market_fit": market_fit,
        "labour_fit": labour_fit,
        "cost_fit": cost_fit,
        "regulatory_fit": reg_fit,
        "risk_fit": risk_fit,
        "infrastructure_fit": infra_fit,
        "target_country_code": country_code,
    }
