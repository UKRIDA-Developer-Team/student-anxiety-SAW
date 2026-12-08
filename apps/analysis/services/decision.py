"""
Decision logic for Opsi B: V level, category mapping and dominant factors.

Pure functions - no DB/HTTP dependencies.
"""
from __future__ import annotations

from typing import Any, Dict, List

from . import scoring_config


# V levels: low < 0.35, medium 0.35-0.60, high > 0.60.
# The category now depends on V only (no symptom score, no overrides).
CATEGORY_BY_V_LEVEL = {
    "high": "RISIKO_TINGGI",
    "medium": "RISIKO_SEDANG",
    "low": "RISIKO_RENDAH",
}


def v_level(V: float, thresholds: Dict[str, float] = None) -> str:
    """Classify V using the existing low/high thresholds."""
    thresholds = thresholds or scoring_config.DEFAULT_THRESHOLDS
    v_low = thresholds.get("v_low", scoring_config.DEFAULT_THRESHOLDS["v_low"])
    v_high = thresholds.get("v_high", scoring_config.DEFAULT_THRESHOLDS["v_high"])
    if V > v_high:
        return "high"
    elif V < v_low:
        return "low"
    else:
        return "medium"


def get_dominant_factors(
    factor_scores: Dict[str, float],  # normalized r_i
    factor_contributions: Dict[str, float],  # w_i * r_i
    threshold_r: float = 0.70,
    max_factors: int = 3,
) -> List[Dict[str, Any]]:
    """
    Faktor dominan adalah faktor dengan r >= 0.70, diurutkan menurut kontribusi w×r, ambil 3 teratas.
    """
    candidates = []
    for fname, r in factor_scores.items():
        if r >= threshold_r:
            candidates.append({
                "factor": fname,
                "r": r,
                "contribution": factor_contributions.get(fname, 0.0),
            })
    # Sort by contribution descending
    candidates.sort(key=lambda x: x["contribution"], reverse=True)
    return candidates[:max_factors]
