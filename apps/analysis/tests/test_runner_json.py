"""Regression tests for JSONField payloads produced by the run pipeline.

PostgreSQL rejects JSON values containing non-JSON-native objects (psycopg2's
JSON adapter uses the standard library encoder and raises ``TypeError``), while
SQLite silently accepts them. These tests therefore serialize the persisted
payloads with ``json.dumps`` to catch UUID leaks before a Postgres deploy.
"""
import json

import pytest

from apps.analysis.models import (
    Alternative,
    AlternativeCriterionValue,
    Criterion,
    Project,
)
from apps.analysis.services.runner import execute_run


@pytest.mark.django_db
def test_manual_run_payloads_are_json_serializable(django_user_model):
    owner = django_user_model.objects.create_user("json-run@example.com", "pw-12345")
    project = Project.objects.create(name="JSON smoke", owner=owner)
    sleep = Criterion.objects.create(
        project=project, name="sleep_hours", type="cost", weight=0.5, order=1
    )
    study = Criterion.objects.create(
        project=project, name="study_hours_per_day", type="benefit", weight=0.5, order=2
    )
    student = Alternative.objects.create(project=project, label="Student A")
    AlternativeCriterionValue.objects.create(
        alternative=student, criterion=sleep, value=5
    )
    AlternativeCriterionValue.objects.create(
        alternative=student, criterion=study, value=8
    )

    run = execute_run(project, source_type="manual", alternative_ids=[student.id])

    assert run.status == "completed", run.error_message
    # Must not raise TypeError (the production failure mode on Postgres).
    json.dumps(run.config_snapshot)
    json.dumps(run.result)

    assert run.config_snapshot[0]["id"] == str(sleep.id)
    assert run.result["ranking"][0]["alternative"] == str(student.id)


@pytest.mark.django_db
def test_dataset_run_payloads_are_json_serializable(django_user_model):
    owner = django_user_model.objects.create_user("json-ds@example.com", "pw-12345")
    project = Project.objects.create(name="Dataset smoke", owner=owner)
    Criterion.objects.create(
        project=project, name="sleep_hours", type="cost", weight=1.0, order=1
    )
    rows = [
        {"id": "row-1", "label": "Student 1", "values": {"sleep_hours": 5}},
        {"id": "row-2", "label": "Student 2", "values": {"sleep_hours": 8}},
    ]

    run = execute_run(project, source_type="dataset", dataset_rows=rows)

    assert run.status == "completed", run.error_message
    json.dumps(run.config_snapshot)
    json.dumps(run.result)
    assert run.result["ranking"][0]["alternative"] == "row-1"
