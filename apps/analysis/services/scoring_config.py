"""Single source of truth for assessment scoring defaults.

This module is intentionally pure (no Django imports) so the decision and
scoring services can stay testable without the ORM.  Runtime configuration
from ``ParameterSPK`` can override the mutable pieces (weights/thresholds),
but these values are the documented fallback when no configuration exists.
"""
from __future__ import annotations

from . import saw


# Missing a factor means the questionnaire has no answer for it.  Instead of
# silently using 0.0 (which normalizes to the best possible score for a cost
# criterion and the worst for a benefit criterion), use the midpoint of the
# criterion range.  The midpoint normalizes to 0.5 for both directions.
FACTOR_FALLBACK_R = 0.5

# Theory directions.  ``FactorSetting`` rows override these at runtime for
# dataset/manual SAW runs; assessment questionnaire answers use
# QUESTIONNAIRE_DIRECTIONS below.
FACTOR_DIRECTIONS = {
    "study_hours": "benefit",
    "academic_performance": "cost",
    "sleep_hours": "cost",
    "physical_activity": "cost",
    "burnout_score": "benefit",
    "financial_stress": "benefit",
    "family_expectation": "benefit",
}

DEFAULT_THRESHOLDS = {
    "v_low": 0.35,
    "v_high": 0.60,
    "s_high": 0.50,
    "s_critical": 0.80,
    "dominant_r_threshold": 0.70,
    # O2: anxiety score at or above this value triggers immediate follow-up.
    "anxiety_critical": 15.0,
}

SYMPTOM_SCALES = {
    "anxiety_score": {"min": 0, "max": 21},
    "burnout_score": {"min": 0, "max": 10},
    "stress_level": {"min": 1, "max": 10},
}

SYMPTOM_KEYS = tuple(SYMPTOM_SCALES.keys())

# Question factor keys in the admin UI use short names ("anxiety") while the
# scoring payload uses the canonical names ("anxiety_score").
SYMPTOM_KEY_ALIASES = {
    "anxiety": "anxiety_score",
    "anxiety_score": "anxiety_score",
    "burnout": "burnout_score",
    "burnout_score": "burnout_score",
    "stress": "stress_level",
    "stress_level": "stress_level",
}

# Questionnaire options are risk points (higher value = higher risk), not
# real-world units such as hours.  They are normalized per question in
# ``views.map_answers`` and then scored against a 0..1 risk range.
QUESTIONNAIRE_CRITERION_RANGES = {factor: (0.0, 1.0) for factor in saw.RISK_FACTORS}
QUESTIONNAIRE_DIRECTIONS = {factor: "benefit" for factor in saw.RISK_FACTORS}
