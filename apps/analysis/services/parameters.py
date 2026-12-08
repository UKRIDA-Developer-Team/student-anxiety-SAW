"""
Parameter loader for SAW (Opsi B). Loads active ParameterSPK from DB with caching.
Falls back to expert weights if no active params.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from django.core.cache import cache

from apps.analysis.models import ParameterSPK
from apps.analysis.services import saw
from apps.analysis.services.scoring_config import (
    DEFAULT_THRESHOLDS,
    FACTOR_FALLBACK_R,
    SYMPTOM_SCALES,
)


# Expert weights for the seven risk factors (temporary, replace with AHP).
# `stress_level` is removed entirely and has no weight.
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

__all__ = [
    "DEFAULT_THRESHOLDS",
    "EXPERT_WEIGHTS",
    "SYMPTOM_SCALES",
    "get_active_parameters",
    "invalidate_parameters_cache",
]


def _normalize_weights(weights):
    total = sum(float(v) for v in weights.values())
    if total <= 0:
        return dict(weights)
    return {key: float(value) / total for key, value in weights.items()}


def _weights_are_normalized(weights, tolerance=1e-6):
    try:
        return abs(sum(float(v) for v in weights.values()) - 1.0) <= tolerance
    except Exception:
        return False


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


def _merged_thresholds(param_thresholds):
    thresholds = dict(DEFAULT_THRESHOLDS)
    if isinstance(param_thresholds, dict):
        thresholds.update(param_thresholds)
    return thresholds


def _param_config(param):
    return param.config if isinstance(getattr(param, "config", None), dict) else {}


def _parameter_result(param, weights_final, warnings, *, has_active=True):
    model_name = getattr(param, "model_name", None)
    config = _param_config(param)
    return {
        "version": str(param.version),
        "weights_final": dict(weights_final),
        "weights_expert": param.weights_expert or dict(EXPERT_WEIGHTS),
        "weights_data": param.weights_data or {},
        "thresholds": _merged_thresholds(param.thresholds),
        "alpha": param.alpha,
        "n_samples": param.n_samples,
        "method": param.method,
        "warnings": warnings,
        "has_active": has_active,
        "model_name": model_name,
        "is_legacy": (
            not getattr(param, "model_report", None)
            or model_name != "random_forest"
        ),
        "criterion_ranges": config.get("criterion_ranges") or {},
        "factor_fallback_r": config.get("factor_fallback_r", FACTOR_FALLBACK_R),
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
            weights_final = param.weights_final or dict(EXPERT_WEIGHTS)
            warnings = list(param.warnings or [])

            if not _validate_weights_final(weights_final):
                # Fallback to expert weights with warning.
                warnings.append("INVALID_ACTIVE_PARAMS")
                try:
                    import logging

                    logger = logging.getLogger(__name__)
                    logger.warning(f"INVALID_ACTIVE_PARAMS for version {param.version}")
                except Exception:
                    pass
                result = _parameter_result(
                    param, dict(EXPERT_WEIGHTS), warnings, has_active=True
                )
                cache.set(cache_key, result, timeout=300)
                return result

            if not _weights_are_normalized(weights_final):
                # Weights need not be stored exactly at 1.0; normalize a copy
                # so V stays on the documented 0..1 scale.
                warnings.append("WEIGHTS_NOT_NORMALIZED")
                weights_final = _normalize_weights(weights_final)
                try:
                    import logging

                    logger = logging.getLogger(__name__)
                    logger.warning(
                        "WEIGHTS_NOT_NORMALIZED for version %s", param.version
                    )
                except Exception:
                    pass

            result = _parameter_result(param, weights_final, warnings)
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
        "criterion_ranges": {},
        "factor_fallback_r": FACTOR_FALLBACK_R,
    }
    cache.set(cache_key, result, timeout=60)
    return result


def invalidate_parameters_cache():
    cache.delete("saw_active_parameters")

