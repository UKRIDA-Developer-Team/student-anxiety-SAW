import io

import numpy as np
import pandas as pd
import pytest

from apps.analysis.services import mining, preprocessing, saw


CANONICAL_COLUMNS = [
    "study_hours",
    "academic_performance",
    "sleep_hours",
    "physical_activity",
    "anxiety_score",
    "burnout_score",
    "financial_stress",
    "family_expectation",
    "stress_level",
]


def _synthetic_frame(n=180, include_burnout=True, include_stress=True):
    rng = np.random.default_rng(42)
    study = rng.uniform(0, 10, n)
    burnout = rng.uniform(0, 10, n)
    frame = pd.DataFrame(
        {
            "study_hours": study,
            "academic_performance": rng.uniform(40, 100, n),
            "sleep_hours": rng.uniform(3, 10, n),
            "physical_activity": rng.uniform(0, 7, n),
            "financial_stress": rng.uniform(1, 5, n),
            "family_expectation": rng.uniform(1, 5, n),
            "burnout_score": burnout,
            "stress_level": rng.uniform(1, 10, n),
            "anxiety_score": 0.8 * study + 0.6 * burnout + rng.normal(0, 0.3, n),
        }
    )
    if not include_burnout:
        frame = frame.drop(columns=["burnout_score"])
    if not include_stress:
        frame = frame.drop(columns=["stress_level"])
    return frame


def test_random_forest_uses_all_risk_factors_including_burnout_and_stress():
    report = mining.train_weights(
        _synthetic_frame(), alpha=1.0, n_estimators=80
    )

    expected = set(saw.RISK_FACTORS)
    assert expected == set(CANONICAL_COLUMNS) - {"anxiety_score"}
    assert set(report["feature_importances"]) == expected
    assert set(report["weights_final"]) == expected
    assert "burnout_score" in report["feature_importances"]
    assert "stress_level" in report["feature_importances"]
    assert "study_hours" in report["feature_importances"]
    assert report["feature_importances"]["burnout_score"] > 0
    assert report["feature_importances"]["study_hours"] > 0
    assert abs(sum(report["weights_final"].values()) - 1.0) < 1e-9


def test_dataset_without_stress_level_is_a_clear_error():
    with pytest.raises(ValueError, match="MISSING_FEATURE:.*stress_level"):
        mining.train_weights(
            _synthetic_frame(include_stress=False), alpha=1.0, n_estimators=40
        )


def test_dataset_without_burnout_level_is_a_clear_error():
    with pytest.raises(ValueError, match="MISSING_FEATURE:.*burnout_score"):
        mining.train_weights(
            _synthetic_frame(include_burnout=False), alpha=1.0, n_estimators=40
        )


def test_legacy_study_hours_column_is_aliased_to_study_hours():
    csv_bytes = (
        "study_hours_per_day,academic_performance,sleep_hours,physical_activity,"
        "anxiety_score,burnout_score,financial_stress,family_expectation,stress_level\n"
        "6,80,7,3,5,4,2,3,5\n"
    ).encode("utf-8")

    frame = preprocessing.read_csv(io.BytesIO(csv_bytes))

    assert "study_hours" in frame.columns
    assert "study_hours_per_day" not in frame.columns
    assert frame.attrs["legacy_column_aliases"] == [
        "study_hours_per_day->study_hours"
    ]
