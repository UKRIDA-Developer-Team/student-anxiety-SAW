# SAW DSS — Team Interface Contract

Purpose: define stable boundaries between the 4 workstreams so nobody breaks
another person's code by changing a shape, a URL, or a field name without
warning. This is a contract, not an implementation guide — implementation
details (SAW criteria, weights, preprocessing rules) are intentionally left
as placeholders until they are formally specified, per `ruleset.md` §9.

Any change to this document must be agreed by whoever owns the affected
side(s) before it is merged.

---

## 1. Roles and Ownership

| Role | Owns | Primary app(s) |
|---|---|---|
| DSS Engineer | SAW algorithm, scoring, V-based category mapping, ranking | `apps/analysis/services/saw.py`, `scoring.py`, `decision.py`, `recommendations.py`, `AnalysisRun`, `AssessmentResult` |
| Data Mining Engineer | Preprocessing, validation, weighting pipeline | `apps/analysis/services/preprocessing.py`, `mining.py`, `parameters.py`, `MiningDataset`, `ParameterSPK` |
| Frontend Dev A — Inputs & Data/Form Management | Project setup, criteria/alternative entry, data upload forms | Templates + views under `apps/projects/`, `apps/core/` |
| Frontend Dev B — Analysis Outputs | Rankings, charts, result presentation | Templates + views consuming `apps/analysis/` API/results endpoints |

**Rule:** nobody edits another owner's service/module directly. If a shared
change is needed, open the change against this contract first.

---

## 2. Hard Boundary: What Each Side Must Never Assume

- Frontend must never compute SAW scores, normalization, or rankings
  client-side. It only renders what the API returns.
- DSS and Data Mining must never render HTML or know about templates.
  They return data structures only.
- Data Mining owns turning "raw" into a `CriterionValue` row. DSS owns
  turning `CriterionValue` rows into `NormalizedValue` → `WeightedScore` →
  `FinalScore`. DSS never re-cleans data; Data Mining never scores data.
- No one invents criteria, weights, or normalization formulas. Until these
  are formally specified, all such values are treated as **configuration
  input**, not hardcoded logic (see §6).

---

## 3. API Contract (Django REST Framework)

All endpoints are versioned under `/api/v1/`. All responses are JSON.
Auth: session auth (DRF default per current settings), `IsAuthenticated`
required unless stated otherwise. All IDs are UUIDs (strings).

Standard envelope for **errors** (DRF default validation error shape is
acceptable, but must always include a `detail` or field-level errors):

```json
{
  "detail": "Human-readable error message"
}
```
or field-level:
```json
{
  "field_name": ["Error message"]
}
```

Standard **list** response uses DRF pagination already configured:

```json
{
  "count": 0,
  "next": null,
  "previous": null,
  "results": []
}
```

### 3.1 Projects & Setup (owned by: Frontend A ↔ core/projects backend)

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/projects/` | List projects for current user |
| POST | `/api/v1/projects/` | Create project |
| GET | `/api/v1/projects/{id}/` | Retrieve project detail |
| PATCH | `/api/v1/projects/{id}/` | Update project |
| DELETE | `/api/v1/projects/{id}/` | Delete project |
| GET | `/api/v1/projects/{id}/criteria/` | List criteria for a project |
| POST | `/api/v1/projects/{id}/criteria/` | Add a criterion |
| GET | `/api/v1/projects/{id}/alternatives/` | List alternatives (e.g. students/options being evaluated) |
| POST | `/api/v1/projects/{id}/alternatives/` | Add an alternative |
| POST | `/api/v1/projects/{id}/values/` | Submit raw `CriterionValue` entries (bulk) |

`Project` object shape (response):
```json
{
  "id": "uuid",
  "name": "string",
  "description": "string",
  "owner": "uuid",
  "created_at": "iso8601",
  "updated_at": "iso8601",
  "criteria_count": 0,
  "alternatives_count": 0
}
```

`Criterion` object shape:
```json
{
  "id": "uuid",
  "project": "uuid",
  "name": "string",
  "type": "benefit | cost",
  "weight": 0.0,
  "order": 0
}
```
> `weight` and `type` values are **user/config-supplied per project**, not
> globally invented defaults. Frontend must never pre-fill these with
> guessed numbers — leave blank/required until the user or config provides
> them.

`Alternative` object shape:
```json
{
  "id": "uuid",
  "project": "uuid",
  "label": "string",
  "external_ref": "string | null"
}
```

`CriterionValue` (raw input, pre-processing) shape:
```json
{
  "id": "uuid",
  "alternative": "uuid",
  "criterion": "uuid",
  "raw_value": 0.0,
  "source": "manual | import",
  "created_at": "iso8601"
}
```

### 3.2 Data Mining / Preprocessing (owned by: Data Mining Engineer)

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/projects/{id}/preprocess/` | Run preprocessing pipeline on submitted `CriterionValue` rows |
| GET | `/api/v1/projects/{id}/preprocess/status/` | Poll pipeline status |
| GET | `/api/v1/projects/{id}/preprocess/log/` | Retrieve processing log (what was validated/transformed, no silent changes per ruleset §4) |

Response for `preprocess/`:
```json
{
  "run_id": "uuid",
  "status": "pending | running | completed | failed",
  "records_in": 0,
  "records_validated": 0,
  "records_rejected": 0,
  "issues": [
    {"alternative": "uuid", "criterion": "uuid", "reason": "string"}
  ]
}
```
> Preprocessing must never silently drop or alter values (ruleset §4).
> Every rejection/transform must appear in `issues`/log. Frontend A renders
> this log; it does not interpret or hide it.

A project cannot be submitted to DSS (§3.3) until preprocessing status is
`completed`. Backend enforces this; frontend should also disable the
"Run Analysis" action until it sees `completed`, but the enforcement of
record is server-side.

### 3.3 DSS / Analysis (owned by: DSS Engineer)

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/projects/{id}/analysis/run/` | Trigger a SAW `AnalysisRun` on validated data |
| GET | `/api/v1/projects/{id}/analysis/runs/` | List past runs for a project |
| GET | `/api/v1/analysis/analysis/runs/{run_id}/` | Run detail incl. status |
| GET | `/api/v1/analysis/analysis/runs/{run_id}/results/` | Final ranked results |
| GET | `/api/v1/analysis/analysis/runs/{run_id}/sensitivity/` | Sensitivity analysis (planned; not implemented yet) |

> The `analysis/analysis/...` segment is the current mounted path: `saw_dss`
> includes `apps.analysis.api_urls` under `/api/v1/analysis/`, and that module
> prefixes its run routes with `analysis/`. Keep using the named routes rather
> than hardcoding the doubled segment in new clients.

`AnalysisRun` shape:
```json
{
  "id": "uuid",
  "project": "uuid",
  "status": "pending | running | completed | failed",
  "started_at": "iso8601",
  "finished_at": "iso8601 | null",
  "config_snapshot": {}
}
```
> `config_snapshot` freezes the criteria/weights/normalization config used
> for this run, so results stay traceable even if the project's criteria
> change later (ruleset §4 "SAW and DSS: traceable from input to result").

`results/` shape:
```json
{
  "run_id": "uuid",
  "generated_at": "iso8601",
  "ranking": [
    {
      "alternative": "uuid",
      "label": "string",
      "final_score": 0.0,
      "rank": 1,
      "normalized_values": [
        {"criterion": "uuid", "value": 0.0}
      ],
      "weighted_values": [
        {"criterion": "uuid", "value": 0.0}
      ]
    }
  ]
}
```
> This is a decision-support ranking, not a diagnosis. Frontend B must not
> add clinical/diagnostic language around these results (ruleset §5).

### 3.4 Implemented assessment, mining, and core endpoints

These were added after the original contract and are part of the current API.

**Assessment**

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/analysis/assess/` (alias `/assessment/`) | Score one student assessment from question answers |
| GET | `/api/v1/analysis/results/public/{run_id}/` | Public result payload for a stored assessment |

Assessment response includes `run_id`, `V`, `v_level`, factor
scores/contributions, dominant factors, `category`/`category_label`, selected
alternatives, alternative scores, and recommendations. `S`, the override
fields, and the V×S matrix are no longer part of new results; legacy stored
rows keep their old values. It is a screening aid, not a diagnosis.

**Core configuration**

| Method | Endpoint | Purpose |
|---|---|---|
| GET/POST | `/api/v1/core/questions/` | List/create questionnaire questions |
| PATCH/DELETE | `/api/v1/core/questions/{code}/` | Update/delete a question by code |
| PATCH | `/api/v1/core/factors/{factor_key}/` | Set a factor's benefit/cost direction |

**Mining / parameter versions**

| Method | Endpoint | Purpose |
|---|---|---|
| GET/POST | `/api/v1/analysis/mining/datasets/` | List/upload CSV mining datasets |
| GET/DELETE | `/api/v1/analysis/mining/datasets/{id}/` | Dataset detail/delete |
| POST | `/api/v1/analysis/mining/datasets/{id}/train/` | Start background training |
| GET | `/api/v1/analysis/mining/parameters/{id}/` | Parameter version detail |
| PATCH | `/api/v1/analysis/mining/parameters/{id}/expert-weights/` | Edit/recompute expert weights |
| POST | `/api/v1/analysis/mining/parameters/{id}/activate/` | Activate one version |

Rules for parameter versions:

- Only one `ParameterSPK` is active at a time.
- `model_name="random_forest"` means RF actually produced the stored weights.
  Versions with no model report, or with a non-RF model name, are `is_legacy`.
- A malformed active `weights_final` falls back to expert weights and reports
  `INVALID_ACTIVE_PARAMS`; it must never raise or produce a zero-weight factor.
- With no active version, scoring uses expert weights and reports
  `NO_ACTIVE_PARAMS`.

---

## 4. Naming & Type Conventions (binding for all sides)

- Primary keys: UUID string everywhere. Never expose or accept integer PKs.
- Timestamps: ISO 8601 UTC, field names always `created_at` / `updated_at`
  / `started_at` / `finished_at`.
- Enum-like fields (`status`, `type`, `source`) are lowercase snake strings,
  never numeric codes, never localized on the backend.
- Money/score/weight fields: JSON numbers (floats), never strings.
- No field renames without a version bump or explicit sign-off from all
  four owners — a silent rename breaks whoever consumes it.
- Breaking changes require a new path segment (`/api/v2/...`) or an
  explicitly flagged migration window communicated to all 4 people before
  merge.

---

## 5. Frontend Split (Dev A vs Dev B) — avoiding collisions between the two

To avoid both frontend devs touching the same templates/views:

| Area | Owner | Templates root |
|---|---|---|
| Auth, project CRUD, criteria/alternative entry forms, data upload/import forms | Frontend A | `templates/projects/`, `templates/core/` |
| Preprocessing status/log display | Frontend A | `templates/projects/preprocess_*.html` |
| Analysis trigger UI (only the button/state, not calculation) | Frontend A → hands off to B once run starts | `templates/analysis/run_*.html` |
| Ranking tables, charts (Chart.js), sensitivity analysis views | Frontend B | `templates/analysis/results_*.html` |

Shared UI primitives (buttons, layout, nav) go in `templates/base/` and are
jointly owned — changes there need a heads-up to both frontend devs before
merging, since both consume it.

JS/Chart.js data must be consumed only from the `/api/v1/analysis/runs/{id}/results/`
shape in §3.3 — Frontend B does not invent its own aggregation of raw
`CriterionValue`/`NormalizedValue` data; if the results endpoint doesn't
expose a field the chart needs, that's a backend contract change (§4), not
a frontend workaround.

---

## 6. Explicitly Undefined (do not invent, per ruleset.md §9)

The following are **not yet specified** and must stay configurable /
placeholder in all four workstreams until formally provided:

- Concrete list of SAW criteria and their weights
- Normalization formula per criterion type (benefit vs cost)
- Specific preprocessing/cleaning rules (outlier handling, missing values,
  categorical encoding)
- Any clinical/interpretive labeling of results

Any of the four contributors who needs one of these to keep working should
implement against a config object/interface (e.g. `criteria: []`,
`weights: {}` passed in, not hardcoded) and flag it rather than guessing.

---

## 7. Process to Avoid Collisions

1. Before changing any shape in §3 or §4, open a short PR/note describing
   old vs new shape and tag the other 3 owners.
2. Mock/stub the contract shapes (e.g. via DRF's browsable API or a fixture)
   so frontend devs can build against §3 before DSS/Data Mining logic is
   fully implemented.
3. Backend owners (DSS, Data Mining) must keep `config_snapshot` /
   `issues` / `results` shapes backward compatible within a version; add
   fields, don't remove or repurpose them without a version bump.
4. Run the shared test suite (`pytest`) before merging any contract-shape
   change — API tests should assert on these shapes explicitly.
