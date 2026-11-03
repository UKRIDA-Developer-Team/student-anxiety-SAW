"""
Decision logic for Opsi B: symptom status, overrides, decision matrix, dominant factors, recommendations.
Pure functions - no DB/HTTP dependencies.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


# Decision matrix
# V levels: low < 0.35, medium 0.35-0.60, high > 0.60
# S levels: low < 0.50, high >= 0.50
DECISION_MATRIX = {
    ("high", "low"): "PENCEGAHAN_AKTIF",
    ("high", "high"): "TINDAK_LANJUT_SEGERA",
    ("medium", "low"): "PANTAU_BERKALA",
    ("medium", "high"): "ASESMEN_LANJUTAN",
    ("low", "low"): "PANTAU_RUTIN",
    ("low", "high"): "ASESMEN_LANJUTAN",
}

SEVERITY_ORDER = {
    "TINDAK_LANJUT_SEGERA": 0,
    "ASESMEN_LANJUTAN": 1,
    "PENCEGAHAN_AKTIF": 2,
    "PANTAU_BERKALA": 3,
    "PANTAU_RUTIN": 4,
}


def classify_v(V: float, thresholds: Dict[str, float] = None) -> str:
    if thresholds is None:
        thresholds = {"v_low": 0.35, "v_high": 0.60}
    v_low = thresholds.get("v_low", 0.35)
    v_high = thresholds.get("v_high", 0.60)
    if V > v_high:
        return "high"
    elif V < v_low:
        return "low"
    else:
        return "medium"


def classify_s(S: float, thresholds: Dict[str, float] = None) -> str:
    if thresholds is None:
        thresholds = {"s_high": 0.50}
    s_high = thresholds.get("s_high", 0.50)
    if S >= s_high:
        return "high"
    else:
        return "low"


def compute_symptom_status(
    anxiety_score: float = 0,
    burnout_score: float = 0,
    stress_level: float = 0,
    scales: Dict[str, Dict[str, float]] = None,
) -> Dict[str, Any]:
    if scales is None:
        scales = {
            "anxiety_score": {"min": 0, "max": 21},
            "burnout_score": {"min": 0, "max": 10},
            "stress_level": {"min": 1, "max": 10},
        }
    
    # Normalize each symptom
    a_scale = scales.get("anxiety_score", {"min": 0, "max": 21})
    b_scale = scales.get("burnout_score", {"min": 0, "max": 10})
    s_scale = scales.get("stress_level", {"min": 1, "max": 10})
    
    a_norm = (float(anxiety_score) - a_scale["min"]) / (a_scale["max"] - a_scale["min"]) if (a_scale["max"] - a_scale["min"]) > 0 else 0.0
    b_norm = (float(burnout_score) - b_scale["min"]) / (b_scale["max"] - b_scale["min"]) if (b_scale["max"] - b_scale["min"]) > 0 else 0.0
    s_norm = (float(stress_level) - s_scale["min"]) / (s_scale["max"] - s_scale["min"]) if (s_scale["max"] - s_scale["min"]) > 0 else 0.0
    
    # Clip
    a_norm = max(0.0, min(1.0, a_norm))
    b_norm = max(0.0, min(1.0, b_norm))
    s_norm = max(0.0, min(1.0, s_norm))
    
    S = (a_norm + b_norm + s_norm) / 3.0
    S = max(0.0, min(1.0, S))
    
    return {
        "S": S,
        "symptom_scores": {
            "anxiety": a_norm,
            "burnout": b_norm,
            "stress": s_norm,
        },
        "raw": {
            "anxiety_score": anxiety_score,
            "burnout_score": burnout_score,
            "stress_level": stress_level,
        }
    }


def check_overrides(
    self_harm_flag: bool = False,
    anxiety_score: float = 0,
    S: float = 0,
    thresholds: Dict[str, float] = None,
) -> Dict[str, Any]:
    if thresholds is None:
        thresholds = {"s_critical": 0.80}
    
    # Check overrides in order
    if self_harm_flag:
        return {
            "override": True,
            "reason": "O1",
            "category": "TINDAK_LANJUT_SEGERA",
            "message": "Tindak lanjut segera - indikasi risiko diri"
        }
    if float(anxiety_score) >= 15:
        return {
            "override": True,
            "reason": "O2",
            "category": "TINDAK_LANJUT_SEGERA",
            "message": "Tindak lanjut segera - skor kecemasan tinggi"
        }
    if S >= thresholds.get("s_critical", 0.80):
        return {
            "override": True,
            "reason": "O3",
            "category": "TINDAK_LANJUT_SEGERA",
            "message": "Tindak lanjut segera - status gejala kritis"
        }
    return {"override": False}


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


def decide_category(
    V: float,
    S: float,
    self_harm_flag: bool = False,
    anxiety_score: float = 0,
    thresholds: Dict[str, float] = None,
) -> Dict[str, Any]:
    if thresholds is None:
        thresholds = {"v_low": 0.35, "v_high": 0.60, "s_high": 0.50, "s_critical": 0.80}
    
    # Check overrides first
    override_result = check_overrides(self_harm_flag, anxiety_score, S, thresholds)
    if override_result["override"]:
        return {
            "category": override_result["category"],
            "override": True,
            "override_reason": override_result["reason"],
            "v_level": classify_v(V, thresholds),
            "s_level": classify_s(S, thresholds),
        }
    
    v_level = classify_v(V, thresholds)
    s_level = classify_s(S, thresholds)
    category = DECISION_MATRIX.get((v_level, s_level), "ASESMEN_LANJUTAN")
    
    return {
        "category": category,
        "override": False,
        "override_reason": None,
        "v_level": v_level,
        "s_level": s_level,
    }
