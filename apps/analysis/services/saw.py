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


# Default fixed ranges for 6 risk factors (can be overridden)
DEFAULT_CRITERION_RANGES = {
    "study_hours_per_day": (0, 12),
    "academic_performance": (0, 100),
    "sleep_hours": (0, 12),
    "physical_activity": (0, 7),
    "financial_stress": (1, 5),
    "family_expectation": (1, 5),
    # Also support alternative names
    "study_hours": (0, 12),
}


def normalize(values: Sequence[float], criterion_type: str, min_val: float = None, max_val: float = None, use_fixed_range: bool = None) -> list[float]:
    """
    Normalize one criterion's raw values across all alternatives.

    Opsi B: Fixed range normalization by default if min/max provided or from defaults
    - benefit: (x - min) / (max - min)
    - cost:    (max - x) / (max - min)
    Results clipped to [0,1]. Degenerate cases return 0.0 for all.
    """
    values = [float(v) for v in values]
    if not values:
        return []

    # Try to use fixed ranges if specified
    if use_fixed_range or (min_val is not None and max_val is not None):
        vmin = min_val if min_val is not None else min(values)
        vmax = max_val if max_val is not None else max(values)
        if vmax == vmin:
            return [0.0 for _ in values]
        if criterion_type == "benefit":
            result = [(v - vmin) / (vmax - vmin) for v in values]
        elif criterion_type == "cost":
            result = [(vmax - v) / (vmax - vmin) for v in values]
        else:
            raise ValueError(f"Unknown criterion type: {criterion_type!r}")
        result = [max(0.0, min(1.0, r)) for r in result]
        return result

    # Fallback to dataset min-max (backward compatible)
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

    result = [max(0.0, min(1.0, r)) for r in result]
    return result


normalize_fixed_range = normalize


def run_saw(
    alternatives: Sequence[Mapping[str, Any]],
    criteria: Sequence[CriterionLike],
    use_fixed_ranges: bool = True,
    criterion_ranges: Dict[str, tuple] = None,
) -> dict:
    """
    Core SAW computation, shared by both entry points below.
    """
    if not alternatives:
        return {"ranking": []}

    if criterion_ranges is None:
        criterion_ranges = DEFAULT_CRITERION_RANGES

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

    norm_columns: dict[str, list[float]] = {}
    for spec in criterion_specs:
        name = spec["name"]
        ctype = spec["type"]
        if use_fixed_ranges and name in criterion_ranges:
            mn, mx = criterion_ranges[name]
            norm_columns[name] = normalize(raw_columns[name], ctype, min_val=mn, max_val=mx, use_fixed_range=True)
        elif use_fixed_ranges:
            norm_columns[name] = normalize(raw_columns[name], ctype, use_fixed_range=True)
        else:
            norm_columns[name] = normalize(raw_columns[name], ctype, use_fixed_range=False)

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
        # str() keeps the ranking JSON-native: these rows are persisted into
        # AnalysisRun.result, and psycopg2 cannot encode UUID objects.
        alt_dicts.append({"id": str(alt.id), "label": alt.label, "values": values})
    return run_saw(alt_dicts, criteria)
