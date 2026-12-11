"""Seedable Monte Carlo of first-year expansion cost.

Every assumption is explicit and returned with the result: each cost line has a
(low, most_likely, high) triangular distribution; an optional FX shock scales
foreign-currency lines by a normal draw with the given annualised volatility.
The same seed + assumptions always reproduce the same percentiles.
"""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np


def run_simulation(lines: List[Dict[str, Any]], iterations: int, seed: int,
                   fx_volatility_pct: float = 0.0, budget: float | None = None) -> Dict[str, Any]:
    rng = np.random.default_rng(seed)
    totals = np.zeros(iterations)
    per_line = {}
    fx_draw = rng.normal(0.0, fx_volatility_pct / 100.0, iterations) if fx_volatility_pct > 0 else np.zeros(iterations)
    for line in lines:
        lo, mode, hi = float(line["low"]), float(line["most_likely"]), float(line["high"])
        if hi == lo:
            draws = np.full(iterations, mode)
        else:
            draws = rng.triangular(lo, mode, hi, iterations)
        if line.get("fx_exposed", True):
            draws = draws * (1.0 + fx_draw)
        per_line[line["name"]] = draws
        totals += draws

    def pct(a: np.ndarray, q: float) -> float:
        return round(float(np.percentile(a, q)), 2)

    hist_counts, edges = np.histogram(totals, bins=30)
    result = {
        "iterations": iterations,
        "seed": seed,
        "p10": pct(totals, 10), "p50": pct(totals, 50), "p90": pct(totals, 90),
        "mean": round(float(totals.mean()), 2), "std": round(float(totals.std()), 2),
        "min": round(float(totals.min()), 2), "max": round(float(totals.max()), 2),
        "histogram": [{"from": round(float(a), 2), "to": round(float(b), 2), "count": int(c)}
                      for a, b, c in zip(edges[:-1], edges[1:], hist_counts)],
        "lines": [{"name": k, "p10": pct(v, 10), "p50": pct(v, 50), "p90": pct(v, 90)} for k, v in per_line.items()],
        # Contribution to variance (sum of squared standardised impacts) — tornado ordering.
        "sensitivity": sorted(
            [{"name": k, "share_of_variance": round(float(np.var(v) / max(np.var(totals), 1e-9)), 4)}
             for k, v in per_line.items()],
            key=lambda x: -x["share_of_variance"]),
    }
    if budget is not None and budget > 0:
        result["budget"] = budget
        result["probability_within_budget"] = round(float((totals <= budget).mean()), 4)
    return result
