"""Regression tests for questionnaire fallbacks and missing-data handling."""
import pytest

from apps.analysis.models import AssessmentResult, ParameterSPK
from apps.analysis.services import decision, parameters, saw, scoring
from apps.analysis.views import map_answers
from apps.core import dashboard_data as dd
from apps.core.models import Question, QuestionOption, QuestionSection


@pytest.fixture(autouse=True)
def clear_parameter_cache():
    from django.core.cache import cache

    cache.clear()
    yield
    cache.clear()


def _section(code="sec-test"):
    return QuestionSection.objects.create(code=code, title="Test", order=1)


def _question(code, factor_key, *, question_type="factor", values=(0, 1, 2, 3), section=None):
    section = section or _section(f"sec-{code}")
    question = Question.objects.create(
        section=section,
        code=code,
        text=f"Question {code}",
        factor_key=factor_key,
        question_type=question_type,
    )
    for index, value in enumerate(values):
        QuestionOption.objects.create(
            question=question,
            code=chr(65 + index),
            label=f"Option {index}",
            value=value,
            order=index,
        )
    return question


@pytest.mark.django_db
def test_questionnaire_higher_option_means_higher_risk():
    _question("sleep", "sleep_hours")

    low = map_answers({"sleep": 0})
    high = map_answers({"sleep": 3})

    assert low["factors"]["sleep_hours"] == 0.0
    assert high["factors"]["sleep_hours"] == 1.0

    low_result = scoring.assess_student(**low)
    high_result = scoring.assess_student(**high)

    assert low_result["factor_scores"]["sleep_hours"] == 0.0
    assert high_result["factor_scores"]["sleep_hours"] == 1.0
    assert high_result["V"] > low_result["V"]


@pytest.mark.django_db
def test_multiple_questions_for_one_factor_are_averaged():
    _question("sleep_a", "sleep_hours")
    _question("sleep_b", "sleep_hours")

    mapped = map_answers({"sleep_a": 3, "sleep_b": 0})

    assert mapped["factors"]["sleep_hours"] == pytest.approx(0.5)
    assert mapped["factor_sources"]["sleep_hours"] == "answered"


@pytest.mark.django_db
def test_missing_factor_uses_neutral_fallback_and_is_not_dominant():
    result = scoring.assess_student({"sleep_hours": 1.0}, questionnaire=True)

    assert result["factor_scores"]["academic_performance"] == pytest.approx(0.5)
    assert result["factor_status"]["academic_performance"] == "fallback"
    assert result["factor_status"]["sleep_hours"] == "measured"
    assert "MISSING_FACTOR:academic_performance" in result["warnings"]
    assert "FACTOR_FALLBACK:academic_performance:neutral" in result["warnings"]
    assert "academic_performance" not in result["recommendation_scores"]
    assert all(
        item["factor"] != "academic_performance"
        for item in result["dominant_factors"]
    )
    assert all(
        rec.get("key") != "academic_performance"
        for rec in result["recommendations"]
    )


@pytest.mark.django_db
def test_missing_anxiety_is_not_used_for_recommendations():
    result = scoring.assess_student({"sleep_hours": 1.0}, symptoms={}, questionnaire=True)

    assert "anxiety_score" not in result["recommendation_scores"]
    assert result["symptom_scores"] == {}
    assert result["symptom_status"]["anxiety"] == "missing"
    assert "S" not in result
    assert "s_measured" not in result
    assert "MISSING_SYMPTOM:anxiety_score" in result["warnings"]
    assert "NO_SYMPTOM_DATA" in result["warnings"]


@pytest.mark.django_db
def test_anxiety_is_a_map_input_without_an_s_score():
    result = scoring.assess_student(
        {"sleep_hours": 0.0},
        symptoms={"anxiety_score": 10},
        questionnaire=True,
    )

    assert result["symptom_scores"] == {"anxiety": pytest.approx(10 / 21)}
    assert result["recommendation_scores"]["anxiety_score"] == pytest.approx(10 / 21)
    assert "S" not in result
    assert "MISSING_SYMPTOM:anxiety_score" not in result["warnings"]


def test_v_level_uses_existing_thresholds_and_maps_to_new_categories():
    assert decision.v_level(0.61) == "high"
    assert decision.v_level(0.60) == "medium"
    assert decision.v_level(0.35) == "medium"
    assert decision.v_level(0.34) == "low"
    assert decision.CATEGORY_BY_V_LEVEL == {
        "high": "RISIKO_TINGGI",
        "medium": "RISIKO_SEDANG",
        "low": "RISIKO_RENDAH",
    }


@pytest.mark.django_db
def test_unmapped_and_unknown_questions_are_reported():
    _question("sleep", "sleep_hours")
    _question("blank", "")
    _question("unknown", "not_a_factor")
    _question("no_options", "study_hours", values=())

    mapped = map_answers({"sleep": 1, "blank": 1, "unknown": 1, "no_options": 1})

    assert "UNMAPPED_QUESTION:blank" in mapped["warnings"]
    assert "UNKNOWN_FACTOR:unknown:not_a_factor" in mapped["warnings"]
    assert "QUESTION_WITHOUT_OPTIONS:no_options" in mapped["warnings"]
    assert "NO_QUESTIONS_FOR_FACTOR:academic_performance" in mapped["warnings"]


@pytest.mark.django_db
def test_non_normalised_weights_are_normalised_with_warning():
    weights = {factor: 1.0 for factor in saw.RISK_FACTORS}
    ParameterSPK.objects.create(
        version="not-normalised",
        is_active=True,
        weights_final=weights,
        weights_expert=weights,
        weights_data={},
    )

    params = parameters.get_active_parameters(force_refresh=True)

    assert "WEIGHTS_NOT_NORMALIZED" in params["warnings"]
    assert sum(params["weights_final"].values()) == pytest.approx(1.0)


@pytest.mark.django_db
def test_dashboard_does_not_report_missing_anxiety_as_zero():
    missing = AssessmentResult.objects.create(
        symptoms={},
        symptom_scores={},
        V=0.5,
        S=None,
    )
    measured = AssessmentResult.objects.create(
        symptoms={"anxiety_score": 2},
        symptom_scores={"anxiety": 2 / 21},
        V=0.5,
        S=0.1,
    )

    assert dd.MAX_SKOR == 21
    assert dd._skor_anxiety(missing) is None
    assert dd._skor_anxiety(measured) == 2

    rows = {row["id"]: row for row in dd.get_recent_responses()}
    assert rows[str(missing.pk)]["skor"] == "-"
    assert rows[str(measured.pk)]["skor"] == 2


@pytest.mark.django_db
def test_burnout_symptom_question_feeds_the_saw_factor():
    _question("burnout", "burnout", question_type="symptom")

    mapped = map_answers({"burnout": 3})

    assert mapped["factors"]["burnout_score"] == pytest.approx(1.0)
    assert "burnout_score" not in mapped["symptoms"]
    assert mapped["factor_sources"]["burnout_score"] == "answered"

    result = scoring.assess_student(**mapped)

    assert result["factor_scores"]["burnout_score"] == pytest.approx(1.0)
    assert result["recommendation_scores"]["burnout_score"] == pytest.approx(1.0)
    assert "S" not in result
    assert "override_reason" not in result


@pytest.mark.django_db
def test_stress_question_is_ignored_and_reported_as_unknown():
    _question("sleep", "sleep_hours")
    _question("stress", "stress", question_type="symptom")

    mapped = map_answers({"sleep": 1, "stress": 2})

    assert "stress_level" not in mapped["factors"]
    assert "stress_level" not in mapped["symptoms"]
    assert "UNKNOWN_SYMPTOM_KEY:stress:stress" in mapped["warnings"]

    result = scoring.assess_student(**mapped)

    assert "stress_level" not in result["factor_scores"]
    assert "stress_level" not in result["recommendation_scores"]


@pytest.mark.django_db
def test_invalid_eight_weight_parameter_falls_back_to_expert_weights():
    stale = {
        "study_hours": 0.09,
        "academic_performance": 0.09,
        "sleep_hours": 0.17,
        "physical_activity": 0.09,
        "burnout_score": 0.12,
        "financial_stress": 0.14,
        "family_expectation": 0.20,
        "stress_level": 0.10,
    }
    ParameterSPK.objects.create(
        version="stale-eight",
        is_active=True,
        weights_final=stale,
        weights_expert=stale,
        weights_data={},
    )

    params = parameters.get_active_parameters(force_refresh=True)

    assert "INVALID_ACTIVE_PARAMS" in params["warnings"]
    assert set(params["weights_final"]) == set(saw.RISK_FACTORS)
    assert "stress_level" not in params["weights_final"]
    assert sum(params["weights_final"].values()) == pytest.approx(1.0)

    result = scoring.assess_student({"sleep_hours": 1.0}, questionnaire=True)
    assert result["V"] is not None
