"""
Complete scoring pipeline for Opsi B: SAW risk index V, category and
recommendations.

V is the only risk index. There is no symptom score S, no override and no
V x S decision matrix.
"""
from __future__ import annotations

from typing import Any, Dict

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
    Compute V from the configured risk factors (8 by default).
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

    # Build criteria specs for the configured risk factors.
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
    weights: Dict[str, float] = None,
    thresholds: Dict[str, float] = None,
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
    are already 0..1 risk scores and anxiety keeps its clinical scale. Direct
    API submissions keep the legacy real-unit interpretation.

    Missing factors are scored as the neutral midpoint of their range so V
    stays defined, but they are excluded from the recommendation map: the map
    must never recommend from a criterion the student did not answer.
    """
    extra_warnings = list(warnings or [])

    # Accept a wrapped payload for direct API callers:
    # {"factors": {...}, "symptoms": {...}, "questionnaire": true, ...}
    if isinstance(factors, dict) and isinstance(factors.get("factors"), dict):
        payload = factors
        factors = payload.get("factors") or {}
        if symptoms is None:
            symptoms = payload.get("symptoms") or {}
        questionnaire = bool(payload.get("questionnaire", questionnaire))
        factor_sources = payload.get("factor_sources", factor_sources)
        symptom_sources = payload.get("symptom_sources", symptom_sources)
        extra_warnings.extend(payload.get("warnings") or [])

    factors = factors if isinstance(factors, dict) else {}
    symptoms = symptoms if isinstance(symptoms, dict) else {}
    factor_sources = dict(factor_sources or {})
    symptom_sources = dict(symptom_sources or {})

    # Factors: prefer the dedicated factor key, falling back to a symptom key
    # only when the same dimension is not supplied as a factor. Burnout is a
    # normal risk factor now, so legacy burnout symptom payloads still
    # contribute to V. stress_level was removed entirely.
    factors_clean = {}
    for key in saw.RISK_FACTORS:
        raw = factors.get(key, symptoms.get(key))
        value = _coerce_float(raw)
        if value is not None:
            factors_clean[key] = value

    # Anxiety is the only remaining symptom input. It is not part of V; it is
    # a map criterion for Konseling.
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
    # measured dominant factors or generate recommendations.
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

    # Keep normalized symptom values for display and for the map. Missing
    # values are excluded, never treated as zero.
    symptom_scores = {}
    symptom_raw = {}
    symptom_status = {}
    for key in scoring_config.SYMPTOM_KEYS:
        value = symptoms_clean.get(key)
        display_key = key.removesuffix("_score").removesuffix("_level")
        if value is None:
            all_warnings.append(f"MISSING_SYMPTOM:{key}")
            symptom_sources.setdefault(key, "missing")
            symptom_status[display_key] = "missing"
            continue

        scale = scoring_config.SYMPTOM_SCALES[key]
        span = float(scale["max"]) - float(scale["min"])
        normalized = (value - float(scale["min"])) / span if span > 0 else 0.0
        normalized = max(0.0, min(1.0, normalized))
        symptom_scores[display_key] = normalized
        symptom_raw[key] = value
        symptom_status[display_key] = "measured"

    if not symptom_scores:
        all_warnings.append("NO_SYMPTOM_DATA")

    # The map receives measured risk-factor r values plus anxiety. Fallback
    # factors are deliberately absent.
    recommendation_scores = dict(measured_scores)
    if "anxiety" in symptom_scores:
        recommendation_scores["anxiety_score"] = symptom_scores["anxiety"]

    level = decision.v_level(saw_result["V"], thresholds)
    category = decision.CATEGORY_BY_V_LEVEL.get(level, "RISIKO_SEDANG")

    selection = recommendations.select_alternatives(
        recommendation_scores, level
    )
    recs = recommendations.build_recommendations(
        category=category,
        v_level=level,
        selection=selection,
    )

    return {
        "V": saw_result["V"],
        "factor_scores": saw_result["factor_scores"],
        "factor_contributions": saw_result["factor_contributions"],
        "dominant_factors": dominant,
        "symptom_scores": symptom_scores,
        "symptom_raw": symptom_raw,
        "category": category,
        "decision": category,
        "v_level": level,
        "recommendation_scores": recommendation_scores,
        "selected_alternatives": selection["selected"],
        "alternative_scores": selection["scores"],
        "dominant_criterion": selection["dominant"],
        "recommendation_fallback": selection["fallback"],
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
