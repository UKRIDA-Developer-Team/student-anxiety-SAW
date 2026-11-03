"""
Simple Additive Weighting (SAW) — Opsi B implementation.
Pure method only.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence, Union

# A "criterion spec" can be a Criterion model instance or a plain dict
CriterionLike = Any

# 6 risk factors for SAW (Opsi B)
RISK_FACTORS = [
    "study_hours_per_day",
    "academic_performance",
    "sleep_hours",
    "physical_activity",
    "financial_stress",
    "family_expectation",
]

# Symptoms (excluded from SAW V, go to S)
SYMPTOMS = ["anxiety_score", "burnout_score", "stress_level"]


def _spec(criterion: CriterionLike, attr: str) -> Any:
    """Read an attribute from either a dict-like or a Criterion instance."""
    if isinstance(criterion, Mapping):
        return criterion[attr]
    return getattr(criterion, attr)


def normalize_fixed_range(values: Sequence[float], criterion_type: str) -> list[float]:
    """
    Normalize using fixed range: benefit (x - min)/(max - min), cost (max - x)/(max - min)
    Results clipped to [0,1]. Degenerate cases return 0.0 for all.
    """
    values = [float(v) for v in values]
    if not values:
        return []

    vmax = max(values)
    vmin = min(values)

    if vmax == vmin:
        return [0.0 for _ in values]

    if criterion_type == "benefit":
        result = [(v - vmin) / (vmax - vmin) for v in values]
    elif criterion_type == "cost":
        result = [(vmax - v) / (vmax - vmin) for v in values]
    else:
        raise ValueError(f"Unknown criterion type: {criterion_type!r}")

    # Clip to [0,1]
    result = [max(0.0, min(1.0, r)) for r in result]
    return result


# Keep old function for backward compat
def normalize(values: Sequence[float], criterion_type: str) -> list[float]:
    """
    Normalize one criterion's raw values across all alternatives.
    DEPRECATED in behavior per Opsi B - now uses fixed range normalization.
    Kept for backward compatibility.
    """
    values = [float(v) for v in values]
    if not values:
        return []

    vmax = max(values)
    vmin = min(values)

    if vmax == vmin:
        return [0.0 for _ in values]

    if criterion_type == "benefit":
        # Use fixed range as per Opsi B
        result = [(v - vmin) / (vmax - vmin) for v in values]
    elif criterion_type == "cost":
        result = [(vmax - v) / (vmax - vmin) for v in values]
    else:
        raise ValueError(f"Unknown criterion type: {criterion_type!r}")

    result = [max(0.0, min(1.0, r)) for r in result]
    return result
