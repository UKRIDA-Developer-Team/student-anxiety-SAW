"""
Parameter loader for SAW (Opsi B). Loads active ParameterSPK from DB with caching.
Falls back to expert weights if no active params.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from django.core.cache import cache

from apps.analysis.models import ParameterSPK
from apps.analysis.services import saw


# Expert weights as per plan (temporary, replace with AHP)
EXPERT_WEIGHTS = {
    "study_hours": 0.10,
    "academic_performance": 0.10,
    "sleep_hours": 0.19,
    "physical_activity": 0.10,
    "burnout_score": 0.13,
    "financial_stress": 0.16,
    "family_expectation": 0.22,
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


def _validate_weights_final(weights_final):
    try:
        if not isinstance(weights_final, dict):
            raise ValueError("invalid")
        required = set(saw.RISK_FACTORS)
        if set(weights_final.keys()) != required:
            raise ValueError("invalid keys")
        total = 0.0
        for k in required:
            v = weights_final[k]
            # Check numeric
            fv = float(v)
            if fv < 0 or not (fv == fv):  # negative or NaN
                raise ValueError("invalid value")
            total += fv
        if total <= 0:
            raise ValueError("zero sum")
        return True
    except Exception:
        return False


def get_active_parameters(force_refresh: bool = False) -> Dict[str, Any]:
    cache_key = "saw_active_parameters"
    if not force_refresh:
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

    try:
        param = ParameterSPK.objects.filter(is_active=True).first()
        if param:
            weights_final = param.weights_final or dict(EXPERT_WEIGHTS)
            if not _validate_weights_final(weights_final):
                # Fallback to expert weights with warning
                warnings = list(param.warnings or [])
                warnings.append("INVALID_ACTIVE_PARAMS")
                try:
                    import logging

                    logger = logging.getLogger(__name__)
                    logger.warning(f"INVALID_ACTIVE_PARAMS for version {param.version}")
                except Exception:
                    pass
                result = {
                    "version": str(param.version),
                    "weights_final": dict(EXPERT_WEIGHTS),
                    "weights_expert": param.weights_expert or dict(EXPERT_WEIGHTS),
                    "weights_data": param.weights_data or {},
                    "thresholds": param.thresholds or dict(DEFAULT_THRESHOLDS),
                    "alpha": param.alpha,
                    "n_samples": param.n_samples,
                    "method": param.method,
                    "warnings": warnings,
                    "has_active": True,
                    "model_name": getattr(param, "model_name", None),
                    "is_legacy": (not getattr(param, "model_report", None) or getattr(param, "model_name", None) != "random_forest"),
                }
                cache.set(cache_key, result, timeout=300)
                return result

            model_name = getattr(param, "model_name", None)
            is_legacy = (not getattr(param, "model_report", None) or model_name != "random_forest")
            result = {
                "version": str(param.version),
                "weights_final": dict(weights_final),
                "weights_expert": param.weights_expert or dict(EXPERT_WEIGHTS),
                "weights_data": param.weights_data or {},
                "thresholds": param.thresholds or dict(DEFAULT_THRESHOLDS),
                "alpha": param.alpha,
                "n_samples": param.n_samples,
                "method": param.method,
                "warnings": list(param.warnings or []),
                "has_active": True,
                "model_name": model_name,
                "is_legacy": is_legacy,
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
        "model_name": None,
        "is_legacy": True,
    }
    cache.set(cache_key, result, timeout=60)
    return result


def invalidate_parameters_cache():
    cache.delete("saw_active_parameters")

