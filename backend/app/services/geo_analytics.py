"""
Geospatial analytics for competitor search results.

Everything here is computed from the businesses the provider actually returned. Providers
return a *sample* (OSM: community-mapped businesses, Google: top text-search matches), so
all outputs are descriptive statistics of that sample, not a market census. "Gaps" are
areas of the search circle with no returned business: an analytical inference, never
evidence of unmet demand.
"""

import math
import statistics
from collections import Counter
from typing import Any, Dict, List, Sequence

EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2)
    return 2 * EARTH_RADIUS_KM * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def dbscan(points: Sequence[tuple], eps_km: float = 0.6, min_samples: int = 3) -> List[int]:
    """Minimal DBSCAN with haversine distance. Returns a cluster label per point (-1 = noise).

    O(n^2), fine for the <= 50 results a search returns.
    """
    n = len(points)
    labels = [None] * n
    neighbours = [
        [j for j in range(n) if haversine_km(points[i][0], points[i][1], points[j][0], points[j][1]) <= eps_km]
        for i in range(n)
    ]
    cluster = -1
    for i in range(n):
        if labels[i] is not None:
            continue
        if len(neighbours[i]) < min_samples:
            labels[i] = -1
            continue
        cluster += 1
        labels[i] = cluster
        queue = list(neighbours[i])
        while queue:
            j = queue.pop()
            if labels[j] == -1:
                labels[j] = cluster
            if labels[j] is not None:
                continue
            labels[j] = cluster
            if len(neighbours[j]) >= min_samples:
                queue.extend(neighbours[j])
    return [label if label is not None else -1 for label in labels]


def compute_competitor_analytics(items: Sequence[Any], center_lat: float, center_lng: float,
                                 radius_m: int, truncated: bool = False,
                                 complete_radius_km: float | None = None) -> Dict[str, Any]:
    """`truncated`: the provider hit its result cap. `complete_radius_km`: when it returned the
    nearest places, the sample is complete inside this distance, so density is measured there."""
    radius_km = max(radius_m, 1) / 1000.0
    density_radius_km = min(radius_km, max(complete_radius_km, 0.05)) if complete_radius_km else radius_km
    area_km2 = math.pi * density_radius_km ** 2
    matched = [it for it in items if getattr(it, "industry_match", None) is not False]
    pts = [(it.latitude, it.longitude) for it in matched]

    distances = [haversine_km(center_lat, center_lng, la, lo) for la, lo in pts]
    bands = {"0-1 km": 0, "1-3 km": 0, "3-5 km": 0, "5+ km": 0}
    for d in distances:
        key = "0-1 km" if d < 1 else "1-3 km" if d < 3 else "3-5 km" if d < 5 else "5+ km"
        bands[key] += 1

    # Mean nearest-neighbour distance (spatial dispersion of the sample)
    nn = []
    for i, (la, lo) in enumerate(pts):
        others = [haversine_km(la, lo, pts[j][0], pts[j][1]) for j in range(len(pts)) if j != i]
        if others:
            nn.append(min(others))

    labels = dbscan(pts) if len(pts) >= 3 else [-1] * len(pts)
    clusters = []
    for c in sorted(set(lb for lb in labels if lb >= 0)):
        members = [matched[i] for i, lb in enumerate(labels) if lb == c]
        clat = sum(m.latitude for m in members) / len(members)
        clng = sum(m.longitude for m in members) / len(members)
        clusters.append({
            "cluster_id": c,
            "size": len(members),
            "center": {"lat": round(clat, 5), "lng": round(clng, 5)},
            "distance_from_center_km": round(haversine_km(center_lat, center_lng, clat, clng), 2),
            "top_categories": [k for k, _ in Counter(m.category for m in members).most_common(3)],
        })
    clusters.sort(key=lambda c: -c["size"])

    # Coverage grid: split the bounding square into 3x3 cells; cells inside the circle
    # with no returned business are reported as "no mapped businesses" (not "demand gaps").
    empty_cells = []
    if pts and not truncated:  # a capped sample says nothing about the cells it did not reach
        lat_step = (radius_km * 2 / 3) / 111.32
        lng_step = (radius_km * 2 / 3) / (111.32 * max(0.1, math.cos(math.radians(center_lat))))
        for r in range(3):
            for c in range(3):
                cell_lat = center_lat - radius_km / 111.32 + lat_step * (r + 0.5)
                cell_lng = center_lng - radius_km / (111.32 * max(0.1, math.cos(math.radians(center_lat)))) + lng_step * (c + 0.5)
                if haversine_km(center_lat, center_lng, cell_lat, cell_lng) > radius_km:
                    continue
                occupied = any(abs(la - cell_lat) <= lat_step / 2 and abs(lo - cell_lng) <= lng_step / 2 for la, lo in pts)
                if not occupied:
                    empty_cells.append({"lat": round(cell_lat, 5), "lng": round(cell_lng, 5)})

    inside = sum(1 for d in distances if d <= density_radius_km + 1e-9)
    lower_bound = truncated and complete_radius_km is None
    return {
        "sample_size": len(items),
        "sample_truncated": truncated,
        "density_is_lower_bound": lower_bound,
        "density_radius_km": round(density_radius_km, 2),
        "industry_matched": len(matched),
        "context_only": len(items) - len(matched),
        "search_area_km2": round(area_km2, 2),
        "density_per_km2": round(inside / area_km2, 3) if area_km2 else 0.0,
        "distance_bands": bands,
        "median_distance_km": round(statistics.median(distances), 2) if distances else None,
        "mean_nearest_neighbour_km": round(sum(nn) / len(nn), 3) if nn else None,
        "clusters": clusters,
        "category_mix": dict(Counter(it.category for it in matched).most_common(8)),
        "cells_without_mapped_businesses": empty_cells,
        "method_note": (
            ("The provider returned its maximum number of results, so density is a lower bound. " if lower_bound else "")
            + (f"The provider returned the nearest businesses up to its limit, so density is measured within {density_radius_km:.1f} km. "
               if truncated and not lower_bound else "")
            + "Computed from the returned sample only. Clusters use DBSCAN (eps 0.6 km, min 3). "
            "Cells without mapped businesses are an analytical inference, not evidence of unmet demand."
        ),
    }
