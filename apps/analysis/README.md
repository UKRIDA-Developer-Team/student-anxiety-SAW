# apps.analysis — SAW student-anxiety DSS

Django port of `SPK2026_SAW_cutver.ipynb`, per
`SAW_DJANGO_IMPLEMENTATION_PLAN.md`.

## Wiring into a project

1. Copy the `apps/analysis` folder into your Django project (so it sits
   next to other `apps/*` packages).
2. Add to `INSTALLED_APPS`:
   ```python
   INSTALLED_APPS = [
       ...,
       "rest_framework",   # assumed available — see "Assumptions" below
       "apps.analysis",
   ]
   ```
3. Include the URLs (adjust the prefix as you like):
   ```python
   urlpatterns = [
       ...,
       path("api/", include("apps.analysis.urls")),
   ]
   ```
4. Run migrations and load the default anxiety-domain seed data:
   ```bash
   python manage.py migrate analysis
   python manage.py loaddata initial_criteria.json
   python manage.py loaddata initial_recommendation_groups.json
   ```

## File map (per the plan's decisions)

- `models.py` — `Project`, `Criterion`, `Alternative`,
  `AlternativeCriterionValue`, `RecommendationGroup`, `AnalysisRun`.
  Criteria, weights, and cost/benefit direction are all admin-editable
  (`admin.py`) — nothing is hardcoded to the 9 anxiety columns.
- `services/saw.py` — **pure SAW only**: `normalize()`, `run_saw()`
  (normalize → weight → rank → JSON, matching `DSS_ENGINEER.md`'s
  response shape), plus the two entry points
  `run_saw_from_dataset()` (dataset-row alternatives) and
  `run_saw_from_alternatives()` (user-defined named alternatives) —
  both funnel into the same `run_saw()` core. No rendering, no
  re-cleaning, no ML.
- `services/insights.py` — the non-spec extras, kept out of `saw.py`:
  `compute_urgency_levels()` (qcut tertiles, ported from the
  notebook's `pd.qcut(df["urgency_score"], q=3, ...)`), and
  `compute_recommendations()` / `attach_recommendations()` (ported
  from the notebook's `ALTERNATIVE_MAP` / `recommend_actions()`, now
  driven by admin-configured `RecommendationGroup` rows, capped to the
  top 5 per alternative).
- `services/runner.py` — orchestration used by the views: builds
  `AnalysisRun.config_snapshot`, calls `saw.py` then `insights.py`,
  persists the result. Contains no SAW math itself.
- `serializers.py`, `views.py`, `urls.py` — the two endpoints:
  - `POST .../analysis/run/`
  - `GET .../analysis/runs/{id}/results/`
- `fixtures/initial_criteria.json` — seeds a default `Project` plus
  the 9 anxiety criteria from the notebook's `CRITERIA_CONFIG`, equal
  weights (`1/9` each, matching the notebook's actual code — its
  markdown comment says "8 kriteria" but `CRITERIA_CONFIG` has 9
  entries including `stress_level`).
- `fixtures/initial_recommendation_groups.json` — seeds the 5 action
  groups from the notebook's `ALTERNATIVE_MAP` (Belajar, Tidur,
  Olahraga, Konseling, Rekreasi), threshold `0.6` each, matching the
  notebook's default.
- `tests/` — unit tests for `saw.py` and `insights.py` verified
  against the notebook's formulas (12/12 passing, run standalone
  with plain `unittest`/manual runner since they need no Django app
  registry — `saw.py` and `insights.py` have no Django imports).

## Request/response shapes

### `POST .../analysis/run/`

Dataset-based:
```json
{
  "project": 1,
  "source_type": "dataset",
  "dataset_reference": {"source": "data_mining.StudentRecord", "ids": [101, 102]},
  "dataset_rows": [
    {"id": 101, "study_hours_per_day": 8.0, "academic_performance": 60, "...": "..."},
    {"id": 102, "study_hours_per_day": 3.0, "academic_performance": 85, "...": "..."}
  ]
}
```
`dataset_rows` must already be validated/cleaned — this app does not
fetch or re-clean data itself (that is Data Mining's domain per spec).
`dataset_reference` is optional and only recorded for traceability.

User-defined:
```json
{
  "project": 1,
  "source_type": "manual",
  "alternative_ids": [5, 6, 7]
}
```
(Create `Alternative` + `AlternativeCriterionValue` rows first, e.g.
via the admin or a separate CRUD endpoint you add.)

Response (both cases): the `AnalysisRun`, including:
```json
{
  "id": 42,
  "project": 1,
  "source_type": "dataset",
  "status": "completed",
  "config_snapshot": [{"id": 1, "name": "study_hours_per_day", "type": "benefit", "weight": 0.111}, "..."],
  "result": {
    "ranking": [
      {
        "alternative": 101,
        "label": "Row 101",
        "final_score": 0.71,
        "rank": 1,
        "normalized_values": {"study_hours_per_day": 1.0, "...": "..."},
        "weighted_values": {"study_hours_per_day": 0.111, "...": "..."},
        "urgency_level": "Tinggi",
        "recommendations": [
          {"group": "Konseling", "score": 0.82, "threshold": 0.6},
          {"group": "Tidur", "score": 0.7, "threshold": 0.6}
        ]
      }
    ]
  }
}
```

### `GET .../analysis/runs/{id}/results/`

Returns the same `AnalysisRun` representation as above for an
already-completed run.

## Assumptions made (nothing in the plan specified these)

- **Django REST Framework** is used for the two endpoints (matches
  the `POST`/`GET ... /results/` REST style implied by
  `DSS_ENGINEER.md`). Swap `views.py`/`serializers.py` for plain
  `JsonResponse`-based views if the target project doesn't use DRF.
- **Dataset row ownership**: since a "Data Mining" app/model wasn't
  provided, `run_saw_from_dataset` / the `dataset` run path accept
  already-validated row dicts directly (`dataset_rows`) rather than
  fetching them from a concrete model. `dataset_reference` is a loose
  JSON pointer for traceability — wire it to the real Data Mining
  model/IDs when that app exists, and have the view fetch
  `dataset_rows` from it instead of accepting them in the request body.
- **`DSS_ENGINEER.md` itself wasn't uploaded** — the `run_saw()`
  response shape and endpoint paths were taken verbatim from what
  `SAW_DJANGO_IMPLEMENTATION_PLAN.md` quotes from it. Double check
  against the actual spec file if anything doesn't line up.
