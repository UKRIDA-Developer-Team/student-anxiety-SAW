"""
Parameter loader for SAW (Opsi B). Loads active ParameterSPK from DB with caching.
Falls back to expert weights if no active params.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from django.core.cache import cache

from apps.analysis.models import ParameterSPK


# Expert weights as per plan (temporary, replace with AHP)
EXPERT_WEIGHTS = {
    "study_hours_per_day": 0.12,
    "academic_performance": 0.12,
    "sleep_hours": 0.22,
    "physical_activity": 0.12,
    "financial_stress": 0.18,
    "family_expectation": 0.24,
}

# Alternative names mapping
WEIGHT_KEYS = list(EXPERT_WEIGHTS.keys())

# Thresholds
DEFAULT_THRESHOLDS = {
    "v_low": 0.35,
    "v_high": 0.60,
    "s_high": 0.50,
    "s_critical": 0.80,
    "dominant_r_threshold": 0.70,
}

# Symptom scales
SYMPTOM_SCALES = {
    "anxiety_score": {"min": 0, "max": 21},
    "burnout_score": {"min": 0, "max": 10},
    "stress_level": {"min": 1, "max": 10},
}


def get_active_parameters(force_refresh: bool = False) -> Dict[str, Any]:
    cache_key = "saw_active_parameters"
    if not force_refresh:
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

    try:
        param = ParameterSPK.objects.filter(is_active=True).first()
        if param:
            result = {
                "version": str(param.version),
                "weights_final": param.weights_final or dict(EXPERT_WEIGHTS),
                "weights_expert": param.weights_expert or dict(EXPERT_WEIGHTS),
                "weights_data": param.weights_data or {},
                "thresholds": param.thresholds or dict(DEFAULT_THRESHOLDS),
                "alpha": param.alpha,
                "n_samples": param.n_samples,
                "method": param.method,
                "warnings": list(param.warnings or []),
                "has_active": True,
            }
            cache.set(cache_key, result, timeout=300)
            return result
    except Exception:
        pass

    # Fallback to expert weights
    result = {
        "version": "expert-fallback",
        "weights_final": dict(EXPERT_WEIGHTS),
        "weights_expert": dict(EXPERT_WEIGHTS),
        "weights_data": {},
        "thresholds": dict(DEFAULT_THRESHOLDS),
        "alpha": 0.5,
        "n_samples": 0,
        "method": "expert",
        "warnings": ["NO_ACTIVE_PARAMS"],
        "has_active": False,
    }
    cache.set(cache_key, result, timeout=60)
    return result


def invalidate_parameters_cache():
    cache.delete("saw_active_parameters")
