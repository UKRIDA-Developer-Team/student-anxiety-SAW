"""
Non-spec extras layered on top of saw.py's ranking output:
    - urgency_level bucketing (qcut tertiles), ported from the notebook's
      pd.qcut(df["urgency_score"], q=3, labels=[...]) cell.
    - recommendation mapping (action groups), ported from the notebook's
      ALTERNATIVE_MAP / recommend_actions(), generalized to admin-configured
      RecommendationGroup rows instead of a hardcoded dict, and capped to
      the top 5 recommendations per alternative.

Neither function touches saw.py's core algorithm; both simply consume
the `ranking` list saw.run_saw() already produced for one AnalysisRun.
"""
from __future__ import annotations

from typing import Any, Iterable, Sequence

import pandas as pd

DEFAULT_URGENCY_LABELS = ("Rendah", "Sedang", "Tinggi")


def compute_urgency_levels(
    ranking: Sequence[dict],
    labels: Sequence[str] = DEFAULT_URGENCY_LABELS,
):
    """
    Bucket each ranking row's final_score into tertiles (qcut), mirroring
    the notebook's `pd.qcut(df["urgency_score"], q=3, labels=[...])`.

    Mutates and returns `ranking` with an added "urgency_level" key per
    row. Falls back to a median split when there aren't enough distinct
    scores for 3 quantile bins (e.g. very small runs or many ties) —
    same fallback idea as the notebook's manual-input helper.
    """
    if not ranking:
        return ranking

    scores = pd.Series([row["final_score"] for row in ranking])

    if scores.nunique() < 3:
        median = scores.median()
        low, high = labels[0], labels[-1]
        for row, score in zip(ranking, scores):
            row["urgency_level"] = low if score <= median else high
        return ranking

    levels = pd.qcut(scores, q=3, labels=list(labels), duplicates="drop")
    for row, level in zip(ranking, levels):
        row["urgency_level"] = str(level)
    return ranking


def compute_recommendations(
    normalized_values: dict[str, float],
    groups: Iterable[Any],
    default_threshold: float = 0.6,
    top_n: int = 5,
    min_recommendations: int = 1,
) -> list[dict]:
    """
    Score each RecommendationGroup as the mean of `normalized_values`
    over its linked criteria (same idea as the notebook's
    `norm_row[cols].mean()` per alternative in ALTERNATIVE_MAP).

    Groups scoring >= their own threshold (falling back to
    `default_threshold` when a group has none set) are returned, sorted
    by score descending, capped to `top_n`. If nothing clears the
    threshold, the single highest-scoring group is returned instead —
    same "always give at least one recommendation" behaviour as
    `recommend_actions()` in the notebook.
    """
    scored = []
    for group in groups:
        criterion_names = [c.name for c in group.criteria.all()]
        relevant = [
            normalized_values[name]
            for name in criterion_names
            if name in normalized_values
        ]
        if not relevant:
            continue
        threshold = group.threshold if group.threshold is not None else default_threshold
        scored.append(
            {
                "group": group.name,
                "score": sum(relevant) / len(relevant),
                "threshold": threshold,
            }
        )

    scored.sort(key=lambda s: s["score"], reverse=True)
    picked = [s for s in scored if s["score"] >= s["threshold"]]
    if len(picked) < min_recommendations and scored:
        picked = scored[:min_recommendations]

    return picked[:top_n]


def attach_recommendations(
    ranking: Sequence[dict],
    groups: Iterable[Any],
    default_threshold: float = 0.6,
    top_n: int = 5,
):
    """Attach a capped, ranked "recommendations" list to every ranking row."""
    group_list = list(groups)
    for row in ranking:
        row["recommendations"] = compute_recommendations(
            row["normalized_values"],
            group_list,
            default_threshold=default_threshold,
            top_n=top_n,
        )
    return ranking
