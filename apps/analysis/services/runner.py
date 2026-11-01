"""
Glue between the two HTTP endpoints and the pure saw.py / insights.py
services. Nothing in here does normalization/weighting/ranking math
itself — it only wires models to those modules and persists the result.
"""
from __future__ import annotations

from typing import Any, Iterable, Sequence

from django.utils import timezone

from ..models import AlternativeCriterionValue, Alternative, AnalysisRun, Project
from . import insights, saw


def _build_config_snapshot(criteria) -> list[dict]:
    # IDs are stringified on purpose: JSONField values must be JSON-native.
    # SQLite tolerates UUID objects, but psycopg2's JSON adapter uses the
    # standard library encoder and raises TypeError on PostgreSQL.
    return [
        {"id": str(c.id), "name": c.name, "type": c.type, "weight": c.weight}
        for c in criteria
    ]


def execute_run(
    project: Project,
    source_type: str,
    dataset_rows: Sequence[dict] | None = None,
    dataset_reference: dict | None = None,
    alternative_ids: Iterable[int] | None = None,
    criteria_ids: Iterable[int] | None = None,
    recommendation_threshold: float | None = None,
) -> AnalysisRun:
    """
    Create an AnalysisRun, execute the SAW pipeline for it (dataset-based
    or user-defined alternatives), attach urgency levels + top-5
    recommendations, and persist everything. Never raises for pipeline
    failures — the run is saved with status=FAILED and error_message
    set instead, so callers always get a persisted, inspectable record.
    """
    criteria_qs = project.criteria.all()
    if criteria_ids:
        criteria_qs = criteria_qs.filter(id__in=list(criteria_ids))
    criteria = list(criteria_qs)
    if not criteria:
        raise ValueError("Project has no criteria configured.")

    run = AnalysisRun.objects.create(
        project=project,
        source_type=source_type,
        status=AnalysisRun.Status.RUNNING,
        dataset_reference=dataset_reference,
        config_snapshot=_build_config_snapshot(criteria),
        started_at=timezone.now(),
    )

    try:
        if source_type == AnalysisRun.SourceType.DATASET:
            if not dataset_rows:
                raise ValueError(
                    "dataset_rows is required for source_type='dataset'. "
                    "This app consumes already-validated rows; it does not "
                    "fetch or clean data itself."
                )
            saw_result = saw.run_saw_from_dataset(dataset_rows, criteria)

        elif source_type == AnalysisRun.SourceType.MANUAL:
            alternatives = Alternative.objects.filter(
                project=project, id__in=list(alternative_ids or [])
            ).prefetch_related("criterion_values__criterion")
            if not alternatives.exists():
                raise ValueError(
                    "No matching Alternatives found for source_type='manual'."
                )
            saw_result = saw.run_saw_from_alternatives(alternatives, criteria)

        else:
            raise ValueError(f"Unknown source_type: {source_type!r}")

        ranking = saw_result["ranking"]
        insights.compute_urgency_levels(ranking)

        groups = project.recommendation_groups.prefetch_related("criteria")
        insights.attach_recommendations(
            ranking, groups, default_threshold=recommendation_threshold or 0.6
        )

        run.result = {"ranking": ranking}
        run.status = AnalysisRun.Status.COMPLETED

    except Exception as exc:  # noqa: BLE001 - persist any failure on the run
        run.status = AnalysisRun.Status.FAILED
        run.error_message = str(exc)
        run.result = None

    finally:
        run.finished_at = timezone.now()
        run.save()

    return run
