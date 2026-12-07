"""
Complete scoring pipeline for Opsi B: SAW + symptoms + decision + recommendations.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from . import decision, parameters, recommendations, saw, scoring_config


def _dedupe(items):
    """Keep warning order stable while removing duplicates."""
    seen = set()
    out = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        out.append(item)
    return out


def _coerce_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def get_factor_directions():
    """Get factor directions from FactorSetting with the shared fallback."""
    result = dict(scoring_config.FACTOR_DIRECTIONS)
    try:
        from apps.analysis.models import FactorSetting

        for fs in FactorSetting.objects.all():
            result[fs.factor_key] = fs.criterion_type
    except Exception:
        pass
    return result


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

    # Build criteria specs for the seven factors.
    criteria = []
    for fname in saw.RISK_FACTORS:
        w = float(weights.get(fname, 0.0))
        ctype = directions.get(
            fname, scoring_config.FACTOR_DIRECTIONS.get(fname, "benefit")
        )
        criteria.append({"name": fname, "type": ctype, "weight": w})

    # Create single alternative
    alt = {"id": "student", "label": "Student", "values": factors}
    result = saw.run_saw(
        [alt],
        criteria,
        use_fixed_ranges=use_fixed_ranges,
        criterion_ranges=criterion_ranges,
    )

    ranking = result["ranking"][0]
    normalized_values = ranking["normalized_values"]
    weighted_values = ranking["weighted_values"]
    V = ranking["final_score"]

    dominant = decision.get_dominant_factors(
        normalized_values,
        weighted_values,
        threshold_r=thresholds.get(
            "dominant_r_threshold",
            scoring_config.DEFAULT_THRESHOLDS["dominant_r_threshold"],
        ),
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
    directions: Dict[str, str] = None,
    factor_sources: Dict[str, str] = None,
    symptom_sources: Dict[str, str] = None,
    warnings: list = None,
    questionnaire: bool = False,
) -> Dict[str, Any]:
    """
    Complete assessment for a student.

    Questionnaire submissions arrive through ``views.map_answers``: factors
    are already 0..1 risk scores and symptoms are on their clinical scales.
    Direct API submissions keep the legacy real-unit interpretation.

    Missing factors are scored as the neutral midpoint of their range instead
    of 0.0 (which used to look like the best score for cost criteria).  Missing
    symptoms are excluded from S; if none were measured, S is None.
    """
    extra_warnings = list(warnings or [])

    # Accept a wrapped payload for direct API callers:
    # {"factors": {...}, "symptoms": {...}, "questionnaire": true, ...}
    if isinstance(factors, dict) and isinstance(factors.get("factors"), dict):
        payload = factors
        factors = payload.get("factors") or {}
        if symptoms is None:
            symptoms = payload.get("symptoms") or {}
        self_harm_flag = bool(
            payload.get("self_harm_flag")
            or payload.get("selfharm")
            or self_harm_flag
        )
        questionnaire = bool(payload.get("questionnaire", questionnaire))
        factor_sources = payload.get("factor_sources", factor_sources)
        symptom_sources = payload.get("symptom_sources", symptom_sources)
        extra_warnings.extend(payload.get("warnings") or [])

    factors = factors if isinstance(factors, dict) else {}
    symptoms = symptoms if isinstance(symptoms, dict) else {}
    factor_sources = dict(factor_sources or {})
    symptom_sources = dict(symptom_sources or {})

    merged = {}
    merged.update(factors)
    merged.update(symptoms)
    self_harm_flag = bool(
        merged.get("self_harm_flag") or merged.get("selfharm") or self_harm_flag
    )

    # Factors: prefer the dedicated factor key, falling back to a symptom key
    # only when the same dimension is not supplied as a factor.
    factors_clean = {}
    for key in saw.RISK_FACTORS:
        raw = factors.get(key, symptoms.get(key))
        value = _coerce_float(raw)
        if value is not None:
            factors_clean[key] = value

    # Symptoms: prefer the symptom answer for S, falling back to a factor
    # answer for the dimensions that are shared (currently burnout_score).
    symptoms_clean = {}
    for key in scoring_config.SYMPTOM_KEYS:
        raw = symptoms.get(key, factors.get(key))
        value = _coerce_float(raw)
        if value is not None:
            symptoms_clean[key] = value

    params = parameters.get_active_parameters()
    if weights is None:
        weights = params["weights_final"]
    if thresholds is None:
        thresholds = params["thresholds"]
    if scales is None:
        scales = scoring_config.SYMPTOM_SCALES

    all_warnings = list(params.get("warnings", [])) + extra_warnings

    if questionnaire:
        range_map = dict(scoring_config.QUESTIONNAIRE_CRITERION_RANGES)
        if criterion_ranges:
            range_map.update(criterion_ranges)
        directions_map = dict(scoring_config.QUESTIONNAIRE_DIRECTIONS)
        if directions:
            directions_map.update(directions)
    else:
        range_map = dict(saw.DEFAULT_CRITERION_RANGES)
        if criterion_ranges:
            range_map.update(criterion_ranges)
        directions_map = dict(get_factor_directions())
        if directions:
            directions_map.update(directions)

    missing_factors = [
        key for key in saw.RISK_FACTORS if key not in factors_clean
    ]
    factors_for_saw = dict(factors_clean)
    for key in missing_factors:
        minimum, maximum = range_map.get(key, (0.0, 1.0))
        factors_for_saw[key] = (float(minimum) + float(maximum)) / 2.0
        all_warnings.append(f"MISSING_FACTOR:{key}")
        all_warnings.append(f"FACTOR_FALLBACK:{key}:neutral")

    # Compute SAW for risk factors.
    saw_result = compute_saw_score(
        factors_for_saw,
        weights,
        thresholds,
        use_fixed_ranges=use_fixed_ranges,
        criterion_ranges=range_map,
        directions=directions_map,
    )

    # Fallback factors still contribute to V, but they must never appear as
    # measured dominant factors or generate factor recommendations.
    measured_scores = {
        key: value
        for key, value in saw_result["factor_scores"].items()
        if key not in missing_factors
    }
    measured_contributions = {
        key: value
        for key, value in saw_result["factor_contributions"].items()
        if key not in missing_factors
    }
    dominant = decision.get_dominant_factors(
        measured_scores,
        measured_contributions,
        threshold_r=thresholds.get(
            "dominant_r_threshold",
            scoring_config.DEFAULT_THRESHOLDS["dominant_r_threshold"],
        ),
    )

    factor_status = {
        key: ("fallback" if key in missing_factors else "measured")
        for key in saw.RISK_FACTORS
    }

    # Compute symptom status over the measured symptoms only.
    for key in scoring_config.SYMPTOM_KEYS:
        if key not in symptoms_clean:
            all_warnings.append(f"MISSING_SYMPTOM:{key}")
            symptom_sources.setdefault(key, "missing")
    if not symptoms_clean:
        all_warnings.append("NO_SYMPTOM_DATA")

    symptom_result = decision.compute_symptom_status(
        anxiety_score=symptoms_clean.get("anxiety_score"),
        burnout_score=symptoms_clean.get("burnout_score"),
        stress_level=symptoms_clean.get("stress_level"),
        scales=scales,
    )
    S = symptom_result["S"]
    # Keep the status keys aligned with ``symptom_scores`` ("anxiety",
    # "burnout", "stress") so the result page can look them up directly.
    symptom_status = {
        key.removesuffix("_score").removesuffix("_level"): (
            "measured" if key in symptoms_clean else "missing"
        )
        for key in scoring_config.SYMPTOM_KEYS
    }

    # Decide category with overrides.
    decision_result = decision.decide_category(
        V=saw_result["V"],
        S=S,
        self_harm_flag=self_harm_flag,
        anxiety_score=symptoms_clean.get("anxiety_score"),
        thresholds=thresholds,
    )

    # Build recommendations.
    recs = recommendations.build_recommendations(
        category=decision_result["category"],
        dominant_factors=dominant,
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
        "dominant_factors": dominant,
        "symptom_scores": symptom_result["symptom_scores"],
        "symptom_raw": symptom_result["raw"],
        "category": category,
        "decision": decision_label,
        "override": override,
        "override_reason": override_reason,
        "v_level": decision_result["v_level"],
        "s_level": decision_result["s_level"],
        "s_measured": S is not None,
        "recommendations": recs,
        "warnings": _dedupe(all_warnings),
        "parameter_version": params.get("version"),
        "factor_status": factor_status,
        "symptom_status": symptom_status,
        "factor_sources": factor_sources,
        "symptom_sources": symptom_sources,
        "fallback_factors": missing_factors,
        "measured_factors": [
            key for key in saw.RISK_FACTORS if key not in missing_factors
        ],
        "factor_fallback_r": scoring_config.FACTOR_FALLBACK_R,
        "questionnaire": bool(questionnaire),
    }
