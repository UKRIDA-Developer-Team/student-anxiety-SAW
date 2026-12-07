"""
Decision logic for Opsi B: symptom status, overrides, decision matrix, dominant factors, recommendations.
Pure functions - no DB/HTTP dependencies.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import scoring_config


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
    thresholds = thresholds or scoring_config.DEFAULT_THRESHOLDS
    v_low = thresholds.get("v_low", scoring_config.DEFAULT_THRESHOLDS["v_low"])
    v_high = thresholds.get("v_high", scoring_config.DEFAULT_THRESHOLDS["v_high"])
    if V > v_high:
        return "high"
    elif V < v_low:
        return "low"
    else:
        return "medium"


def classify_s(S: Optional[float], thresholds: Dict[str, float] = None) -> str:
    if S is None:
        return "unknown"
    thresholds = thresholds or scoring_config.DEFAULT_THRESHOLDS
    s_high = thresholds.get("s_high", scoring_config.DEFAULT_THRESHOLDS["s_high"])
    if S >= s_high:
        return "high"
    else:
        return "low"


def compute_symptom_status(
    anxiety_score: Optional[float] = None,
    burnout_score: Optional[float] = None,
    stress_level: Optional[float] = None,
    scales: Dict[str, Dict[str, float]] = None,
) -> Dict[str, Any]:
    """Average the symptoms that were actually measured.

    Missing symptoms are excluded rather than treated as zero.  When none of
    the three symptoms were measured, ``S`` is ``None`` so callers can skip
    symptom-based overrides and tell the respondent that the status is
    unknown.
    """
    scales = scales or scoring_config.SYMPTOM_SCALES
    provided = {
        "anxiety_score": anxiety_score,
        "burnout_score": burnout_score,
        "stress_level": stress_level,
    }

    raw = {}
    symptom_scores = {}
    measured = {}
    for key, value in provided.items():
        if value is None:
            measured[key] = False
            continue
        try:
            value = float(value)
        except (TypeError, ValueError):
            measured[key] = False
            continue

        scale = scales.get(key, scoring_config.SYMPTOM_SCALES[key])
        span = float(scale["max"]) - float(scale["min"])
        normalized = (value - float(scale["min"])) / span if span > 0 else 0.0
        normalized = max(0.0, min(1.0, normalized))

        raw[key] = value
        measured[key] = True
        # ``symptom_scores`` uses short display keys consumed by result.js.
        display_key = key.removesuffix("_score").removesuffix("_level")
        symptom_scores[display_key] = normalized

    if not symptom_scores:
        return {
            "S": None,
            "symptom_scores": {},
            "raw": {},
            "measured": measured,
        }

    S = sum(symptom_scores.values()) / len(symptom_scores)
    return {
        "S": max(0.0, min(1.0, S)),
        "symptom_scores": symptom_scores,
        "raw": raw,
        "measured": measured,
    }


def check_overrides(
    self_harm_flag: bool = False,
    anxiety_score: Optional[float] = None,
    S: Optional[float] = None,
    thresholds: Dict[str, float] = None,
) -> Dict[str, Any]:
    thresholds = thresholds or scoring_config.DEFAULT_THRESHOLDS

    # Check overrides in order.  O2 and O3 are skipped when their input was
    # not measured; absence of data must not be treated as a zero score.
    if self_harm_flag:
        return {
            "override": True,
            "reason": "O1",
            "category": "TINDAK_LANJUT_SEGERA",
            "message": "Tindak lanjut segera - indikasi risiko diri"
        }
    anxiety_critical = thresholds.get(
        "anxiety_critical", scoring_config.DEFAULT_THRESHOLDS["anxiety_critical"]
    )
    if anxiety_score is not None and float(anxiety_score) >= float(anxiety_critical):
        return {
            "override": True,
            "reason": "O2",
            "category": "TINDAK_LANJUT_SEGERA",
            "message": "Tindak lanjut segera - skor kecemasan tinggi"
        }
    s_critical = thresholds.get(
        "s_critical", scoring_config.DEFAULT_THRESHOLDS["s_critical"]
    )
    if S is not None and S >= float(s_critical):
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
    S: Optional[float],
    self_harm_flag: bool = False,
    anxiety_score: Optional[float] = None,
    thresholds: Dict[str, float] = None,
) -> Dict[str, Any]:
    thresholds = thresholds or scoring_config.DEFAULT_THRESHOLDS

    # Check overrides first
    override_result = check_overrides(self_harm_flag, anxiety_score, S, thresholds)
    if override_result["override"]:
        return {
            "category": override_result["category"],
            "override": True,
            "override_reason": override_result["reason"],
            "v_level": classify_v(V, thresholds),
            "s_level": classify_s(S, thresholds),
            "s_measured": S is not None,
        }

    v_level = classify_v(V, thresholds)
    s_level = classify_s(S, thresholds)

    if S is None:
        # No symptom data: use the low-symptom branch so a high V can still
        # trigger active prevention, but never a symptom-based escalation.
        category = DECISION_MATRIX.get((v_level, "low"), "ASESMEN_LANJUTAN")
    else:
        category = DECISION_MATRIX.get((v_level, s_level), "ASESMEN_LANJUTAN")

    return {
        "category": category,
        "override": False,
        "override_reason": None,
        "v_level": v_level,
        "s_level": s_level,
        "s_measured": S is not None,
    }
