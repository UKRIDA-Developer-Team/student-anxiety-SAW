"""
Simple Additive Weighting (SAW) — pure method only.

This module owns exactly what DSS_ENGINEER.md scopes to SAW:
    normalize -> weight -> rank -> JSON

It does NOT:
    - render anything (no plotting, no templates)
    - re-clean or impute data (that's Data Mining's job upstream)
    - do any ML / Random Forest
    - compute urgency_level buckets or recommendation mappings
      (those live in insights.py, operating on this module's output)

Ported from the notebook's `normalize_saw` / weighted-sum cells, made
generic over an admin-defined criteria list instead of a hardcoded
9-column schema.

Two entry points build on the same core `run_saw()`:
    - run_saw_from_dataset(...)      -> dataset-row alternatives
    - run_saw_from_alternatives(...) -> user-defined named alternatives
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence, Union

# A "criterion spec" can be a Criterion model instance or a plain dict
# with at least {"name": ..., "type": "benefit"|"cost", "weight": ...}.
CriterionLike = Any


def _spec(criterion: CriterionLike, attr: str) -> Any:
    """Read an attribute from either a dict-like or a Criterion instance."""
    if isinstance(criterion, Mapping):
        return criterion[attr]
    return getattr(criterion, attr)


def normalize(values: Sequence[float], criterion_type: str) -> list[float]:
    """
    Normalize one criterion's raw values across all alternatives.

    - benefit: x / max(x)
    - cost:    (max(x) - x) / (max(x) - min(x))

    Both formulas map to 0..1 range. Degenerate columns (all-equal
    values, or all-zero for benefit) normalize to 0.0 for every
    alternative rather than raising a ZeroDivisionError.
    """
    values = [float(v) for v in values]
    if not values:
        return []

    vmax = max(values)
    vmin = min(values)

    if criterion_type == "benefit":
        if vmax == 0:
            return [0.0 for _ in values]
        return [v / vmax for v in values]

    if criterion_type == "cost":
        denom = vmax - vmin
        if denom == 0:
            return [0.0 for _ in values]
        return [(vmax - v) / denom for v in values]

    raise ValueError(f"Unknown criterion type: {criterion_type!r}")


def run_saw(
    alternatives: Sequence[Mapping[str, Any]],
    criteria: Sequence[CriterionLike],
) -> dict:
    """
    Core SAW computation, shared by both entry points below.

    alternatives: sequence of dicts shaped like
        {"id": <any>, "label": <str>, "values": {criterion_name: raw_value}}
    criteria: sequence of Criterion instances or
        {"name", "type", "weight"} dicts.

    Returns (per DSS_ENGINEER.md):
        {
          "ranking": [
            {
              "alternative": <id>,
              "label": <str>,
              "final_score": <float>,
              "rank": <int>,
              "normalized_values": {criterion_name: float},
              "weighted_values": {criterion_name: float},
            },
            ...
          ]
        }
    Ranking is sorted by final_score descending; rank starts at 1.
    """
    if not alternatives:
        return {"ranking": []}

    criterion_specs = [
        {
            "name": _spec(c, "name"),
            "type": _spec(c, "type"),
            "weight": float(_spec(c, "weight")),
        }
        for c in criteria
    ]

    # Column-wise raw values (missing values default to 0.0).
    raw_columns: dict[str, list[float]] = {
        spec["name"]: [
            float(alt["values"].get(spec["name"], 0.0)) for alt in alternatives
        ]
        for spec in criterion_specs
    }

    norm_columns: dict[str, list[float]] = {
        spec["name"]: normalize(raw_columns[spec["name"]], spec["type"])
        for spec in criterion_specs
    }

    ranking = []
    for i, alt in enumerate(alternatives):
        normalized_values = {
            spec["name"]: norm_columns[spec["name"]][i] for spec in criterion_specs
        }
        weighted_values = {
            spec["name"]: normalized_values[spec["name"]] * spec["weight"]
            for spec in criterion_specs
        }
        final_score = sum(weighted_values.values())
        ranking.append(
            {
                "alternative": alt.get("id"),
                "label": alt.get("label") or str(alt.get("id")),
                "final_score": final_score,
                "normalized_values": normalized_values,
                "weighted_values": weighted_values,
            }
        )

    ranking.sort(key=lambda row: row["final_score"], reverse=True)
    for rank, row in enumerate(ranking, start=1):
        row["rank"] = rank

    return {"ranking": ranking}


def _criterion_names(criteria: Sequence[CriterionLike]) -> list[str]:
    return [_spec(c, "name") for c in criteria]


def run_saw_from_dataset(
    dataset_rows: Iterable[Mapping[str, Any]],
    criteria: Sequence[CriterionLike],
    id_field: str = "id",
    label_field: Union[str, None] = None,
) -> dict:
    """
    Entry point for the dataset-row method: alternative = a row from an
    already-validated dataset (e.g. owned by a Data Mining app). This
    function does not fetch, clean, or impute that data — it expects
    `dataset_rows` to already be validated dicts.

    id_field:    key in each row holding the row's identifier.
    label_field: optional key holding a human-readable label; falls
                 back to "Row <id>" when omitted.
    """
    names = _criterion_names(criteria)
    alternatives = []
    for row in dataset_rows:
        row_id = row.get(id_field)
        label = row.get(label_field) if label_field else f"Row {row_id}"
        values = {name: row[name] for name in names if name in row}
        alternatives.append({"id": row_id, "label": label, "values": values})
    return run_saw(alternatives, criteria)


def run_saw_from_alternatives(
    alternatives: Iterable[Any],
    criteria: Sequence[CriterionLike],
) -> dict:
    """
    Entry point for the user-defined method: alternative = an
    `Alternative` model instance (with related
    `AlternativeCriterionValue`s) or an already-built
    {"id", "label", "values"} dict.
    """
    alt_dicts = []
    for alt in alternatives:
        if isinstance(alt, Mapping):
            alt_dicts.append(alt)
            continue
        # Django Alternative instance: pull its criterion values.
        values = {
            acv.criterion.name: acv.value
            for acv in alt.criterion_values.select_related("criterion").all()
        }
        alt_dicts.append({"id": alt.id, "label": alt.label, "values": values})
    return run_saw(alt_dicts, criteria)
