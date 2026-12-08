"""
Pure-Python tests (no Django app registry needed) for apps.analysis.services.saw,
checking parity with the notebook's normalize_saw()/weighted-sum cells.
"""
import pytest

from apps.analysis.services import parameters, saw, scoring_config


def test_expert_weights_cover_seven_factors_and_sum_to_one():
    assert set(parameters.EXPERT_WEIGHTS) == set(saw.RISK_FACTORS)
    assert len(saw.RISK_FACTORS) == 7
    assert "stress_level" not in saw.RISK_FACTORS
    assert "stress_level" not in saw.DEFAULT_CRITERION_RANGES
    assert "stress_level" not in scoring_config.FACTOR_DIRECTIONS
    assert sum(parameters.EXPERT_WEIGHTS.values()) == pytest.approx(1.0)


def test_known_seven_factor_input_gives_expected_v():
    # Every raw value below normalizes to 0.75 on its fixed range, so V is
    # simply 0.75 * sum(weights) = 0.75.
    factors = {
        "study_hours": 9.0,
        "academic_performance": 25.0,
        "sleep_hours": 3.0,
        "physical_activity": 1.75,
        "burnout_score": 7.5,
        "financial_stress": 4.0,
        "family_expectation": 4.0,
    }
    criteria = [
        {
            "name": name,
            "type": scoring_config.FACTOR_DIRECTIONS[name],
            "weight": parameters.EXPERT_WEIGHTS[name],
        }
        for name in saw.RISK_FACTORS
    ]
    result = saw.run_saw(
        [{"id": "student", "values": factors}],
        criteria,
        use_fixed_ranges=True,
        criterion_ranges=saw.DEFAULT_CRITERION_RANGES,
    )
    assert result["ranking"][0]["final_score"] == pytest.approx(0.75)


def test_normalize_benefit_matches_notebook_formula():
    values = [2.0, 4.0, 8.0]
    result = saw.normalize(values, "benefit")
    # Opsi B: fixed range normalization
    assert result == [(2 - 2) / (8 - 2), (4 - 2) / (8 - 2), (8 - 2) / (8 - 2)]


def test_normalize_cost_matches_notebook_formula():
    values = [2.0, 4.0, 8.0]
    result = saw.normalize(values, "cost")
    vmax, vmin = 8.0, 2.0
    expected = [(vmax - v) / (vmax - vmin) for v in values]
    assert result == expected


def test_normalize_degenerate_column_is_zero_not_error():
    assert saw.normalize([5.0, 5.0, 5.0], "cost") == [0.0, 0.0, 0.0]
    assert saw.normalize([0.0, 0.0], "benefit") == [0.0, 0.0]


def test_run_saw_shape_and_ranking_order():
    criteria = [
        {"name": "sleep_hours", "type": "cost", "weight": 0.5},
        {"name": "anxiety_score", "type": "benefit", "weight": 0.5},
    ]
    alternatives = [
        {"id": 1, "label": "A", "values": {"sleep_hours": 8, "anxiety_score": 2}},
        {"id": 2, "label": "B", "values": {"sleep_hours": 3, "anxiety_score": 9}},
    ]
    result = saw.run_saw(alternatives, criteria)
    ranking = result["ranking"]

    assert set(result.keys()) == {"ranking"}
    assert len(ranking) == 2
    for row in ranking:
        assert set(row.keys()) == {
            "alternative",
            "label",
            "final_score",
            "normalized_values",
            "weighted_values",
            "rank",
        }

    # B has less sleep (higher risk, cost) and higher anxiety (higher risk,
    # benefit) => B should rank as more urgent (rank 1).
    assert ranking[0]["alternative"] == 2
    assert ranking[0]["rank"] == 1
    assert ranking[1]["rank"] == 2
    assert ranking[0]["final_score"] >= ranking[1]["final_score"]


def test_run_saw_empty_alternatives():
    assert saw.run_saw([], [{"name": "x", "type": "benefit", "weight": 1.0}]) == {
        "ranking": []
    }


def test_run_saw_from_dataset_entry_point():
    criteria = [{"name": "anxiety_score", "type": "benefit", "weight": 1.0}]
    rows = [
        {"id": 10, "anxiety_score": 3.0},
        {"id": 11, "anxiety_score": 9.0},
    ]
    result = saw.run_saw_from_dataset(rows, criteria)
    ranking = result["ranking"]
    assert ranking[0]["alternative"] == 11
    assert ranking[0]["label"] == "Row 11"


def test_run_saw_from_alternatives_accepts_plain_dicts():
    criteria = [{"name": "x", "type": "benefit", "weight": 1.0}]
    alts = [{"id": 1, "label": "One", "values": {"x": 5}}]
    result = saw.run_saw_from_alternatives(alts, criteria)
    # With single alternative, all values equal -> normalized to 0.0 (degenerate)
    assert result["ranking"][0]["final_score"] == 0.0
