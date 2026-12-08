"""Unit tests for the per-criterion recommendation map and wording."""
import pytest

from apps.analysis.models import AssessmentResult
from apps.analysis.services import (
    decision,
    parameters,
    recommendations,
    saw,
    scoring,
)
from apps.core import dashboard_data as dd


ALL_CRITERIA = [
    criterion
    for criteria in recommendations.ALTERNATIVE_MAP.values()
    for criterion in criteria
]


def _norm(value=0.5):
    return {criterion: value for criterion in ALL_CRITERIA}


def _selected(selection):
    return [item["alternative"] for item in selection["selected"]]


def test_strongest_criterion_picks_its_alternative_and_category_follows_v():
    norm = _norm(0.0)
    norm["sleep_hours"] = 1.0

    selection = recommendations.select_alternatives(norm, "high")

    assert _selected(selection) == ["Tidur"]
    assert selection["selected"][0]["soft"] is False
    assert decision.CATEGORY_BY_V_LEVEL[decision.v_level(0.70)] == "RISIKO_TINGGI"


def test_konseling_uses_max_not_mean():
    selection = recommendations.select_alternatives(
        {"anxiety_score": 1.0, "burnout_score": 0.0}, "high"
    )

    assert _selected(selection) == ["Konseling"]
    assert selection["scores"]["Konseling"] == 1.0


def test_all_below_threshold_with_low_v_keeps_current_condition():
    selection = recommendations.select_alternatives(_norm(0.5), "low")

    assert selection["selected"] == []
    assert selection["fallback"] is True

    recs = recommendations.build_recommendations(
        "RISIKO_RENDAH", "low", selection
    )
    assert not [rec for rec in recs if rec["type"] == "alternative"]
    maintain = [rec for rec in recs if rec.get("key") == "Pertahankan"]
    assert len(maintain) == 1
    assert "Pertahankan" in maintain[0]["text"]


def test_all_below_threshold_with_medium_v_returns_soft_top_alternative():
    selection = recommendations.select_alternatives(_norm(0.5), "medium")

    assert _selected(selection) == ["Belajar"]
    assert selection["selected"][0]["soft"] is True

    recs = recommendations.build_recommendations(
        "RISIKO_SEDANG", "medium", selection
    )
    alternatives = [rec for rec in recs if rec["type"] == "alternative"]
    assert len(alternatives) == 1
    assert alternatives[0]["text"].startswith(recommendations.SOFT_PREFIX)
    assert all(rec.get("key") != "Pertahankan" for rec in recs)


def test_several_alternatives_above_threshold_are_ranked_and_capped():
    norm = _norm(0.0)
    norm.update(
        {
            "sleep_hours": 0.9,
            "study_hours": 0.8,
            "physical_activity": 0.7,
        }
    )

    selection = recommendations.select_alternatives(norm, "high")
    assert _selected(selection) == ["Tidur", "Belajar", "Olahraga"]
    assert selection["scores"]["Tidur"] == 0.9
    assert selection["scores"]["Belajar"] == 0.8
    assert selection["scores"]["Olahraga"] == 0.7
    assert selection["scores"]["Konseling"] == 0.0

    capped = recommendations.select_alternatives(norm, "high", max_items=2)
    assert _selected(capped) == ["Tidur", "Belajar"]


def test_unanswered_criterion_is_never_used():
    selection = recommendations.select_alternatives({"sleep_hours": 0.9}, "low")

    assert _selected(selection) == ["Tidur"]
    assert "Belajar" not in selection["scores"]

    # An alternative whose every criterion is missing is skipped entirely.
    only_study = recommendations.select_alternatives({"study_hours": 0.0}, "low")
    assert only_study["scores"] == {"Belajar": 0.0}
    assert only_study["selected"] == []


def test_high_category_always_appends_konseling_when_not_selected():
    selection = recommendations.select_alternatives({"sleep_hours": 1.0}, "high")

    recs = recommendations.build_recommendations(
        "RISIKO_TINGGI", "high", selection
    )
    keys = [rec.get("key") for rec in recs]
    assert "Konseling" in keys
    assert keys.index("Tidur") < keys.index("Konseling")
    assert recs[-1]["type"] == "disclaimer"

    # No duplicate when Konseling is already selected by the map.
    selected = recommendations.select_alternatives({"anxiety_score": 1.0}, "high")
    recs = recommendations.build_recommendations(
        "RISIKO_TINGGI", "high", selected
    )
    assert [rec.get("key") for rec in recs].count("Konseling") == 1


def test_expert_weights_have_seven_values_summing_to_one():
    assert set(parameters.EXPERT_WEIGHTS) == set(saw.RISK_FACTORS)
    assert len(parameters.EXPERT_WEIGHTS) == 7
    assert "stress_level" not in parameters.EXPERT_WEIGHTS
    assert sum(parameters.EXPERT_WEIGHTS.values()) == pytest.approx(1.0)


@pytest.mark.django_db
def test_assessment_returns_v_category_and_alternative_scores():
    factors = {name: 1.0 for name in saw.RISK_FACTORS}
    result = scoring.assess_student(
        factors, symptoms={"anxiety_score": 21}, questionnaire=True
    )

    assert result["V"] == pytest.approx(1.0)
    assert result["v_level"] == "high"
    assert result["category"] == "RISIKO_TINGGI"
    assert result["recommendation_scores"]["anxiety_score"] == pytest.approx(1.0)
    assert result["alternative_scores"]["Konseling"] == pytest.approx(1.0)
    assert "S" not in result
    assert "s_level" not in result
    assert "override" not in result
    assert result["recommendations"][0]["priority"] == 1
    assert result["recommendations"][-1]["type"] == "disclaimer"


@pytest.mark.django_db
def test_legacy_category_row_still_renders():
    AssessmentResult.objects.create(
        decision_category="TINDAK_LANJUT_SEGERA",
        V=0.7,
    )

    rows = dd.get_recent_responses()

    assert rows[0]["kategori"] == "kurang_baik"
    assert (
        recommendations.CATEGORY_LABELS["TINDAK_LANJUT_SEGERA"]
        == "Tindak lanjut segera"
    )
