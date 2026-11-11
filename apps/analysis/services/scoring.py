"""
Complete scoring pipeline for Opsi B: SAW + symptoms + decision + recommendations.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from . import parameters, decision, recommendations, saw


# Factor directions (theory)
FACTOR_DIRECTIONS = {
    "study_hours": "benefit",
    "academic_performance": "cost",
    "sleep_hours": "cost",
    "physical_activity": "cost",
    "burnout_score": "benefit",
    "financial_stress": "benefit",
    "family_expectation": "benefit",
}


def get_factor_directions():
    """Get factor directions from FactorSetting with fallback."""
    try:
        from apps.analysis.models import FactorSetting

        directions = {}
        for fs in FactorSetting.objects.all():
            directions[fs.factor_key] = fs.criterion_type
        # Merge with fallback
        result = dict(FACTOR_DIRECTIONS)
        result.update(directions)
        return result
    except Exception:
        return dict(FACTOR_DIRECTIONS)


def compute_saw_score(
    factors: Dict[str, float],
    weights: Dict[str, float] = None,
    thresholds: Dict[str, float] = None,
    use_fixed_ranges: bool = True,
    criterion_ranges: Dict[str, tuple] = None,
    directions: Dict[str, str] = None,
) -> Dict[str, Any]:
    """
    Compute V from the configured risk factors (7 by default).
    """
    if weights is None or thresholds is None:
        # Satu kali ambil parameter aktif untuk kedua kebutuhan.
        params = parameters.get_active_parameters()
    if weights is None:
        weights = params["weights_final"]
    if thresholds is None:
        thresholds = params["thresholds"]
    if directions is None:
        directions = get_factor_directions()
    
    # Build criteria specs for the 6 factors
    criteria = []
    for fname in saw.RISK_FACTORS:
        w = float(weights.get(fname, 0.0))
        ctype = directions.get(fname, FACTOR_DIRECTIONS.get(fname, "benefit"))
        criteria.append({"name": fname, "type": ctype, "weight": w})

    
    # Create single alternative
    alt = {"id": "student", "label": "Student", "values": factors}
    result = saw.run_saw([alt], criteria, use_fixed_ranges=use_fixed_ranges, criterion_ranges=criterion_ranges)
    
    ranking = result["ranking"][0]
    normalized_values = ranking["normalized_values"]
    weighted_values = ranking["weighted_values"]
    V = ranking["final_score"]
    
    dominant = decision.get_dominant_factors(
        normalized_values,
        weighted_values,
        threshold_r=thresholds.get("dominant_r_threshold", 0.70),
    )
    
    return {
        "V": V,
        "factor_scores": normalized_values,  # r_i
        "factor_contributions": weighted_values,  # w_i * r_i
        "dominant_factors": dominant,
        "criteria_used": criteria,
    }


def assess_student(
    factors: Dict[str, float],
    symptoms: Dict[str, float] = None,
    self_harm_flag: bool = False,
    weights: Dict[str, float] = None,
    thresholds: Dict[str, float] = None,
    scales: Dict[str, Dict[str, float]] = None,
    use_fixed_ranges: bool = True,
    criterion_ranges: Dict[str, tuple] = None,
) -> Dict[str, Any]:
    """
    Complete assessment for a student.
    """
    if symptoms is None:
        symptoms = {}
    # Also look for symptoms in factors/top level for flexibility
    merged = {}
    if isinstance(factors, dict):
        merged.update(factors)
    if isinstance(symptoms, dict):
        merged.update(symptoms)
    factors_clean = {k: merged[k] for k in saw.RISK_FACTORS if k in merged}
    symptoms_clean = {
        "anxiety_score": merged.get("anxiety_score", 0),
        "burnout_score": merged.get("burnout_score", 0),
        "stress_level": merged.get("stress_level", 0),
    }
    self_harm_flag = bool(merged.get("self_harm_flag") or merged.get("selfharm") or self_harm_flag)
    
    params = parameters.get_active_parameters()
    if weights is None:
        weights = params["weights_final"]
    if thresholds is None:
        thresholds = params["thresholds"]
    if scales is None:
        scales = {
            "anxiety_score": {"min": 0, "max": 21},
            "burnout_score": {"min": 0, "max": 10},
            "stress_level": {"min": 1, "max": 10},
        }
    
    warnings = list(params.get("warnings", []))
    
    # Compute SAW for risk factors
    saw_result = compute_saw_score(factors_clean, weights, thresholds, use_fixed_ranges=use_fixed_ranges, criterion_ranges=criterion_ranges)

    
    # Compute symptom status
    symptom_result = decision.compute_symptom_status(
        anxiety_score=symptoms_clean.get("anxiety_score", 0),
        burnout_score=symptoms_clean.get("burnout_score", 0),
        stress_level=symptoms_clean.get("stress_level", 0),
        scales=scales,
    )
    
    S = symptom_result["S"]
    
    # Decide category with overrides
    decision_result = decision.decide_category(
        V=saw_result["V"],
        S=S,
        self_harm_flag=self_harm_flag,
        anxiety_score=symptoms_clean.get("anxiety_score", 0),
        thresholds=thresholds,
    )
    
    # Build recommendations
    recs = recommendations.build_recommendations(
        category=decision_result["category"],
        dominant_factors=saw_result["dominant_factors"],
        override_reason=decision_result["override_reason"],
    )
    
    category = decision_result["category"]
    override = decision_result["override"]
    override_reason = decision_result["override_reason"]
    decision_label = category
    if override and override_reason:
        decision_label = "TINDAK_LANJUT_SEGERA"

    return {
        "V": saw_result["V"],
        "S": S,
        "factor_scores": saw_result["factor_scores"],
        "factor_contributions": saw_result["factor_contributions"],
        "dominant_factors": saw_result["dominant_factors"],
        "symptom_scores": symptom_result["symptom_scores"],
        "category": category,
        "decision": decision_label,
        "override": override,
        "override_reason": override_reason,
        "v_level": decision_result["v_level"],
        "s_level": decision_result["s_level"],
        "recommendations": recs,
        "warnings": warnings,
        "parameter_version": params.get("version"),
    }
