# Implementation Plan — Random Forest Weighting + Data Mining Admin Page + Cost/Benefit Criteria

Status: planned (nothing implemented yet)
Scope owners: Data Mining (weighting pipeline), DSS (SAW consumption), Frontend/Admin (portal page)

---

## 1. Goal

Replace the ad-hoc Pearson `|r|` weighting in `train_spk` with a real data mining
model, expose the whole flow in the admin portal, and make cost/benefit a real,
editable part of the SAW configuration.

Concretely:

1. **Random Forest is the primary weighting model.** Feature importances produce
   `weights_data`, blended with expert weights using the existing α rule.
   Pearson correlation and OLS standardized coefficients are **report-only
   comparators**.
2. **Cost/benefit is per factor**, stored in one table, edited from the
   "Manajemen Pertanyaan" page through the existing status chip.
3. **New questions are always active.** The active/inactive control is removed
   from the UI; `is_active` stays in the model for backward compatibility.
4. **New admin page `/portal/admin/data-mining/`** handles upload → preview →
   train → edit expert weights, in one Tailwind page matching the current portal
   style.

Out of scope (deliberately deferred):

- Full preprocessing (dedup, median imputation of outliers, row dropping rules).
  This plan only adds non-destructive profiling so the preview is meaningful.
  The hook (`apps/analysis/services/preprocessing.py`) is created and documented.
- K-Means clustering for the BK recap (design doc §4, optional/last).
- Fixing `map_answers` overwriting duplicate factor answers (see §11).
- Before-activation A/B comparison of the active version vs a candidate RF
  version (ΔV, category changes, rank correlation). Deferred; legacy versions
  stay re-activatable, so rollback is the safety net instead. See §4.4.
- Migrating or re-deriving old `ParameterSPK` weights with the new model. Old
  rows are kept as historical records (see §4.4).

---

## 2. Locked decisions

| Topic | Decision |
| --- | --- |
| Primary mining model | `RandomForestRegressor` on the 6 normalized risk factors, target `anxiety_score` |
| Comparators | Pearson `|r|` (existing) + OLS standardized `|β|` (design doc). Report only, never used for `weights_data` |
| Cost/benefit storage | New `FactorSetting` row per `factor_key` (shared across every question with that factor) |
| Does cost/benefit affect scoring | Yes. `scoring.compute_saw_score()` reads directions from `FactorSetting`; hardcoded map is fallback only |
| Training execution | Synchronous in the HTTP request (spinner in UI) |
| Expert-weight edit | Mutates the existing `ParameterSPK` row, recomputes `weights_final`, logs the edit in `config` |
| Activation | Training always saves inactive; explicit "Aktifkan" button |
| New questions | Forced `is_active=True` server-side; no status control in the modal |
| Legacy `ParameterSPK` rows | Kept and never re-derived with RF; still loadable and activatable; labelled `legacy` instead of mislabelled as RF |
| Legacy expert-weight edits | Allowed; same blend formula, recompute from stored `weights_data` + `alpha`, row stays labelled legacy |
| Legacy A/B comparison | Deferred (see §1 out-of-scope); rollback via re-activation instead |
| Determinism | `random_state=42` everywhere; two runs on the same CSV must yield identical weights |
| Styling | Tailwind only, reusing `brand`/`surface`/`shadow-soft` tokens. No new `<style>` blocks, no raw CSS files |

Known behavior change: existing `ParameterSPK` versions were produced by Pearson
weights and are not numerically comparable with Random Forest versions. They are
not structurally incompatible — SAW only consumes `weights_final` — so they keep
scoring students until an RF version is explicitly activated. The full handling
is specified in §4.4 and must be recorded in `CHANGELOG.md`.

---

## 3. Mining service

### 3.1 `apps/analysis/services/preprocessing.py` (new)

Home for the later cleaning work. For now, profiling only:

- `read_csv(file_obj_or_path) -> pandas.DataFrame`
  - UTF-8 with BOM tolerance (`utf-8-sig`), strip column whitespace, lowercase
    column names, reject empty files.
- `profile_frame(df) -> dict`
  - `columns`, `row_count`, `duplicate_count`
  - `missing` per column (count)
  - `out_of_range` per column, validated against `saw.DEFAULT_CRITERION_RANGES`
    and the symptom scales (anxiety 0–21, burnout 0–10, stress 1–10)
  - `preview` = first 50 rows as JSON-safe `list[dict]`
  - `warnings` list (e.g. `MISSING_TARGET`, `UNKNOWN_COLUMNS`, `EMPTY_DATASET`)
- No imputation, no dropping. The result is explicitly labelled in the UI as
  "validasi dasar — pembersihan belum diterapkan".

### 3.2 `apps/analysis/services/mining.py` (new)

Pure module, no Django imports (same convention as `saw.py`, so pytest can test
it without the app registry).

Constants:

```python
MINING_TARGET = "anxiety_score"
RANDOM_STATE = 42
FEATURES = saw.RISK_FACTORS          # 6 risk factors
DEFAULT_N_ESTIMATORS = 400
```

`train_weights(frame, expert_weights, alpha=None, n_estimators=400) -> dict`:

1. **Guard**
   - Drop rows with a missing/non-numeric target.
   - Median-impute remaining factor gaps (temporary guard until real
     preprocessing lands); drop rows with more than 2 missing factors.
   - `n_valid` is reported and used for the α rule.
2. **Normalize** features with `saw.normalize(..., use_fixed_range=True)` using
   the fixed ranges, so OLS and the V validation operate on the same scale.
3. **Primary model**

   ```python
   RandomForestRegressor(
       n_estimators=n_estimators,
       min_samples_leaf=max(1, n_valid // 100),
       random_state=RANDOM_STATE,
       n_jobs=-1,
   )
   ```

   - `weights_data = feature_importances_ / sum(feature_importances_)`.
   - Also compute `permutation_importance` on the holdout
     (`n_repeats=10`, `random_state=RANDOM_STATE`) and report it as a
     robustness column — it does **not** replace `weights_data`.
   - If the importance total is 0 (degenerate target): fall back to expert
     weights, `method="random_forest_fallback_no_signal"`, warn
     `INSUFFICIENT_SIGNAL`.
4. **Comparators (report only)**
   - Pearson `|r|` per factor vs target (reuse the logic currently in
     `train_spk.py`).
   - OLS: `LinearRegression` on standardized features → `|β|` normalized to sum 1.
5. **Direction check** (design doc §3)
   - Theory direction from `FactorSetting`/fallback map.
   - If `sign(Pearson)` or `sign(OLS β)` contradicts theory, halve that factor's
     importance before normalizing, and append `DIRECTION_CONFLICT:<factor>`.
6. **Blend**

   ```python
   alpha = explicit or (0.5 if n >= 100 else 0.3 if n >= 30 else 0.0)
   weights_final = renormalize(alpha * weights_data + (1 - alpha) * weights_expert)
   ```

7. **Validation** (fixed split, `test_size=0.30`, `random_state=RANDOM_STATE`)
   - RF vs OLS: `R²`, `MAE`, `RMSE` on the holdout.
   - Spearman between V (computed with `weights_final` on holdout features) and
     `anxiety_score`, plus p-value (`scipy.stats.spearmanr`).
   - `WEAK_VALIDITY` when `rho < 0.30` or `p >= 0.05`.
   - Sensitivity: shift each weight ±10%, recompute the ranking on the holdout,
     report the minimum rank correlation (`< 0.90` → `SENSITIVE_WEIGHTS`).
8. **Warnings** collected into a list: `SMALL_SAMPLE` (n < 100),
   `INSUFFICIENT_DATA` (n < 30), `DIRECTION_CONFLICT`, `WEAK_VALIDITY`,
   `INSUFFICIENT_SIGNAL`, `SENSITIVE_WEIGHTS`.

Return shape (stored in `ParameterSPK.model_report`):

```python
{
    "model": "random_forest",
    "n_valid": int,
    "alpha": float,
    "weights_data": {factor: float},
    "weights_expert": {factor: float},
    "weights_final": {factor: float},
    "feature_importances": {factor: float},
    "permutation_importance": {factor: float},
    "comparisons": {
        "pearson": {"weights": {...}, "r": {...}},
        "ols": {"weights": {...}, "beta": {...}},
    },
    "metrics": {
        "random_forest": {"r2": ..., "mae": ..., "rmse": ...},
        "ols": {"r2": ..., "mae": ..., "rmse": ...},
        "spearman_v_anxiety": {"rho": ..., "p_value": ...},
        "sensitivity_min_rank_corr": ...,
    },
    "warnings": [...],
    "range": {"rows_in": int, "rows_used": int, "dropped": int},
}
```

`recompute_final_weights(weights_data, weights_expert, alpha) -> dict` is shared
by training and the expert-weight edit endpoint so both use one formula.

### 3.3 `apps/analysis/management/commands/train_spk.py` (refactor)

Become a thin CLI wrapper over `mining.train_weights`. Keep existing flags
(`--activate`, `--dry-run`, `--alpha`, `--csv`, `--data-source`), add
`--n-estimators`. The command keeps loading data from CSV and prints the same
style of report, now including model/comparator sections. Delete the duplicated
correlation math. Rows it creates must set `model_name="random_forest"` and
populate `model_report`, so CLI-created versions are not mistaken for legacy
ones.

---

## 4. Models and migration

`apps/analysis/migrations/0005_mining_models_and_factor_settings.py`

### 4.1 `FactorSetting` (new, `apps/analysis/models.py`)

| Field | Type |
| --- | --- |
| `factor_key` | `SlugField(unique=True)` |
| `criterion_type` | `CharField(choices=[("benefit","Benefit"),("cost","Cost")])` |
| `updated_at` | `DateTimeField(auto_now=True)` |

Data migration seeds the six factors:

| factor | type |
| --- | --- |
| `study_hours_per_day` | benefit |
| `academic_performance` | cost |
| `sleep_hours` | cost |
| `physical_activity` | cost |
| `financial_stress` | benefit |
| `family_expectation` | benefit |

`parameters.get_factor_directions()` reads these rows, falls back to
`scoring.FACTOR_DIRECTIONS` for anything missing, and is cached per request (no
cross-request cache needed).

### 4.2 `MiningDataset` (new)

| Field | Type |
| --- | --- |
| `id` | `UUIDField(primary_key=True)` |
| `name` | `CharField(max_length=255)` |
| `file` | `FileField(upload_to="mining/datasets/%Y/%m/")` |
| `original_filename` | `CharField(max_length=255)` |
| `size_bytes` | `PositiveIntegerField` |
| `row_count` | `PositiveIntegerField(default=0)` |
| `columns` | `JSONField(default=list)` |
| `profile` | `JSONField(default=dict)` |
| `preview` | `JSONField(default=list)` |
| `status` | `CharField` (`uploaded` / `invalid`) |
| `uploaded_by` | `FK(User, null=True, on_delete=SET_NULL)` |
| `created_at` | `DateTimeField(auto_now_add=True)` |

`Meta.ordering = ["-created_at"]`.

### 4.3 `ParameterSPK` additions (no existing column changed)

| Field | Type |
| --- | --- |
| `dataset` | `FK(MiningDataset, null=True, blank=True, on_delete=SET_NULL)` |
| `model_name` | `CharField(max_length=50, null=True, blank=True)` — **no `"random_forest"` default** |
| `model_report` | `JSONField(default=dict, blank=True)` |
| `created_by` | `FK(User, null=True, on_delete=SET_NULL)` |

`save()` already deactivates sibling rows when `is_active=True`; keep that.

`model_name` must not default to `"random_forest"`: `AddField` copies a default
onto every existing row, which would relabel Pearson-era versions as RF. It is
nullable, the migration explicitly labels existing rows, and the training
service sets `model_name="random_forest"` on new rows.

### 4.4 Legacy `ParameterSPK` compatibility

Old rows are **not** structurally incompatible. Both generations store
`weights_data` / `weights_expert` / `weights_final` on the same six keys, and
SAW consumes only `weights_final`. What differs is provenance and report shape:

| | Old rows (Pearson era) | New rows (RF) |
| --- | --- | --- |
| `weights_data` source | `abs(Pearson r)` normalized | RF feature importances |
| `validation_metrics` | flat (`spearman_correlation`, `status`, `n_used`, `source`, maybe `pearson_v_anxiety`) | nested (`random_forest`/`ols` metrics, Spearman + p, sensitivity) |
| `model_report` | absent (`{}`) | full importance/comparator report |
| Numeric comparability | none (different estimator) | baseline going forward |

Rules:

1. **Keep history untouched.** No data migration or RF re-derivation rewrites
   old `weights_data` / `weights_final` / `method`; the only permitted change is
   an explicit, logged expert-weight edit (§4.4 rule 5). A version ID must always
   mean one thing.
2. **Label, don't guess.**
   - Data migration sets `model_name="legacy"` on every row that already exists,
     preserving `method` (`hybrid_correlation`, `hybrid_fallback`,
     `expert_only`) as the sub-reason.
   - `serialize_parameter()` returns `model_name` and a derived
     `is_legacy = not model_report or model_name != "random_forest"`.
3. **Harden the loader.** `parameters.get_active_parameters()` validates
   `weights_final`: exactly `saw.RISK_FACTORS`, finite numbers, all `>= 0`,
   sum `> 0`. On failure it returns `EXPERT_WEIGHTS` with an
   `INVALID_ACTIVE_PARAMS` warning and logs the version — never a 500, never a
   silent zero-weight factor. The validated `model_name` / `is_legacy` flags are
   included in the cached result for the admin page.
4. **Render both report shapes.** The admin page branches on `is_legacy`
   (see §6.2). Legacy rows never show zero-filled RF importance bars.
5. **Expert weights stay editable on legacy rows.** The blend formula is
   unchanged, so `recompute_final_weights(stored weights_data, new expert
   weights, stored alpha)` remains valid. The row keeps its legacy label and
   appends the same `config["expert_edit_log"]` entry.
6. **Cutover is explicit and reversible.** Deploying activates nothing: the
   currently active version keeps scoring students. The first RF version is
   created inactive. Rollback is re-activating a previous version, which still
   exists with its original fields.
7. **Document the cutoff.** `CHANGELOG.md` and `docs/CONTRACT.md` state that
   versions created before the first RF version are valid for scoring but not
   comparable for reporting, because `weights_data` came from Pearson
   correlation.

---

## 5. API

New module `apps/analysis/api_mining.py`, wired in `apps/analysis/api_urls.py`.
All views use `IsAdminUser`.

Note: patterns are added **without** the `analysis/` prefix so the paths are
`/api/v1/analysis/mining/...` — the existing `analysis/analysis/runs/...`
double prefix is not extended.

| Method | Path | Behavior |
| --- | --- | --- |
| `GET` | `/api/v1/analysis/mining/datasets/` | list, newest first (`count`/`results`, matching `apps.core` API style) |
| `POST` | `/api/v1/analysis/mining/datasets/` | multipart `file` + optional `name`. `.csv` only, 10 MB cap, UTF-8/BOM, UUID storage name. Runs `preprocessing.read_csv` + `profile_frame`, saves `MiningDataset`, returns serialized row |
| `GET` | `/api/v1/analysis/mining/datasets/<uuid>/` | detail incl. `profile` + `preview` |
| `DELETE` | `/api/v1/analysis/mining/datasets/<uuid>/` | delete row + file |
| `POST` | `/api/v1/analysis/mining/datasets/<uuid>/train/` | body `{alpha?, n_estimators?}`. Loads file, calls `mining.train_weights`, creates **inactive** `ParameterSPK` with `model_name="random_forest"`, `model_report`, `weights_*`, `validation_metrics`, `warnings`, `dataset`, `created_by`. Returns serialized parameter |
| `PATCH` | `/api/v1/analysis/mining/parameters/<uuid>/expert-weights/` | body `{weights: {factor: float}}`. Validates exactly the six keys, all `>= 0`, sum `> 0`. Recomputes `weights_final` via `recompute_final_weights`, appends `{at, by, before, after}` to `config["expert_edit_log"]`, saves. Works for RF **and** legacy rows (the blend formula is identical); `model_name` is never changed by this endpoint. Returns updated parameter |
| `POST` | `/api/v1/analysis/mining/parameters/<uuid>/activate/` | sets `is_active=True` (model handles deactivation), invalidates `parameters` cache, returns serialized row. Activating a legacy row is allowed (rollback path); the confirmation lives in the UI |

Shared serializer: `serialize_parameter(param)` returns version, timestamps,
`model_name`, `is_legacy`, method, alpha, n, weights, metrics, comparisons,
warnings, `is_active`, `dataset` summary — used by both the API and the page
view. `is_legacy` is derived (`not model_report or model_name !=
"random_forest"`), never stored separately. For legacy rows the serializer
returns the flat `validation_metrics` as-is and an empty `model_report`, so the
UI can render them without inventing RF numbers.

Errors are returned as `{"detail": "..."}` with 400 (bad input) / 404 / 500
(unexpected), never leaking stack traces.

### Cost/benefit endpoint

`apps/core/api_urls.py`:

```
PATCH /api/v1/core/factors/<slug:factor_key>/
```

`apps/core/api_views.py`: `FactorSettingView(APIView)` with `IsAdminUser`,
accepts `{criterion_type: "benefit"|"cost"}`, validates against
`saw.RISK_FACTORS`, `update_or_create`s the `FactorSetting`, returns
`{factor_key, criterion_type}`. Unknown factor → 404, invalid type → 400.

---

## 6. Admin page `/portal/admin/data-mining/`

### 6.1 View

- `apps/core/urls.py`: `path("portal/admin/data-mining/", views.admin_data_mining, name="admin_data_mining")`.
- `apps/core/views.py`: `admin_data_mining`, decorated with
  `@ensure_csrf_cookie` and `@user_passes_test(_is_admin, login_url="core:admin_login")`.
- Context:
  - `datasets` — newest 20 with row/column counts and status
  - `selected_dataset` — `?dataset=<uuid>` else newest; `None` → empty state
  - `param_versions` — newest 10 `ParameterSPK`, each serialized with
    `model_name` / `is_legacy` for the version selector
  - `selected_param` — `?param=<uuid>` else active else newest; serialized
  - `factor_settings` — six rows keyed by factor
  - `expert_weights` — from selected param else `EXPERT_WEIGHTS`
  - `mining_urls` — upload/list/train/weights/activate URLs for JS
  - `factor_url_template` — `/api/v1/core/factors/` base for the chip
  - `today_label` — required by `portal_base.html` header

### 6.2 Template

`apps/core/templates/core/admin_data_mining.html`, extends `portal_base.html`.
Reuses the existing classes exactly:

- Header: `relative overflow-hidden rounded-3xl border border-brand-100 bg-surface p-8 shadow-soft` + blur circle.
- Cards: `mt-6 rounded-2xl border border-brand-100 bg-surface p-6 shadow-soft`.
- Section title: dot + `text-lg font-bold text-brand-700`.
- Primary button: `rounded-full bg-brand-300 px-5 py-2.5 text-sm font-bold text-brand-900 shadow-soft`.
- Secondary: `rounded-full border border-brand-300/70 bg-white ...`.
- Tables: `w-full text-left text-sm`, `thead.bg-brand-100 ...`, `divide-y divide-brand-100`.
- Inputs: `rounded-xl border border-brand-300/60 bg-white px-4 py-3 ...`.

Four numbered step cards:

1. **Unggah Dataset** — drag/drop zone + file input, dataset table with
   select/delete. Client-side check: `.csv`, ≤ 10 MB, non-empty.
2. **Pratinjau Data** — only when a dataset is selected. Stat chips (rows,
   duplicates, missing, out-of-range), a "Preprocessing: validasi dasar" badge,
   warnings list, and a scrollable first-50-rows table. Empty state otherwise.
3. **Latih Model** — α selector (`auto` / `0` / `0.3` / `0.5`), estimator count,
   "Latih Model" button; server-rendered results for `selected_param` so a reload
   keeps them: version/method/n/α chips, RF importance bars, comparator table
   (Pearson vs OLS), metrics table (RF vs OLS, Spearman, sensitivity), warnings,
   then "Aktifkan" (hidden if already active).
   - Branch on `selected_param.is_legacy`:
     - **RF** → as above.
     - **Legacy** → `Versi lama (Pearson)` badge, method/α/n chips, the stored
       flat `validation_metrics`, and a note that RF metrics do not apply. No
       importance bars and no zero-filled comparison table.
   - Version selector labels each option `RF` or `Legacy`, and the "Aktifkan"
     button on a legacy row opens a confirmation (`Bobot versi ini bukan dari
     Random Forest. Tetap aktifkan?`).
4. **Bobot Pakar** — six number inputs, live sum indicator, "Hitung Ulang",
   resulting `data / expert / final` table, version selector. Works for RF and
   legacy versions; the header badge keeps showing which one is being edited
   after a successful recompute.

Importance bars use native `<progress value=".." max="1" class="h-2 w-full accent-brand-700">`
— no inline CSS and no dynamic Tailwind widths.

### 6.3 JavaScript

`static/js/admin_data_mining.js` — plain IIFE with the same conventions as
`admin_questions.js`:

- read bootstrap JSON from `{{ ...|json_script:"mining-data" }}`
- `fetch` helpers with `X-CSRFToken`, `credentials: "same-origin"`, disable
  buttons while pending
- upload via `FormData`, render preview/stat chips/results with `textContent`
  and `document.createElement` (no `innerHTML` for server data)
- tailwind classes written as full literals (the config scans `static/js`)
- render results from the `is_legacy` flag: never synthesize RF importances or
  metrics for a legacy row; show the stored values only
- no jQuery requirement (portal loads it, but this script does not need it)

### 6.4 Sidebar

`templates/portal_base.html`: add a "Data Mining" entry between "Manajemen
Pertanyaan" and "Feedback User", same markup/highlight logic keyed on
`current == 'admin_data_mining'`.

---

## 7. Cost/benefit chip in Manajemen Pertanyaan

### 7.1 Template

- `admin_questions.html`
  - Header `Status` → `Kriteria`.
  - Replace the switch block with a `data-action="toggle-criterion"` switch:
    same track/knob classes, `bg-brand-700` for cost, `bg-brand-100 ring-1
    ring-brand-300` for benefit (or the inverse — pick one and keep labels
    adjacent so color is not the only signal).
  - Label under the switch: `Benefit` / `Cost`.
  - `question_type == "symptom"` rows: static badge `Gejala`, no switch.
  - Column header tooltip/hint: applies to every question with the same factor.
- `partials/question_modal.html`
  - Remove the "Status Publikasi" fieldset entirely.
  - Add a "Kriteria" select (`benefit`/`cost`) bound to the factor, disabled and
    showing "Tidak berlaku (gejala)" when `question_type == symptom`.
  - Keep the 3-column grid intact (reuse the freed cell for Kriteria).

### 7.2 View / API

- `admin_questions` context: add `factor_settings` keyed by `factor_key`.
- `_question_to_dict`: add `"criterion_type"` (from `FactorSetting`, `None` for
  symptoms) and keep `"faktor"`/`"factor_key"`.
- `_create_or_update_question`:
  - validate `criterion_type` when present (`benefit`/`cost`);
  - on **create**, force `is_active=True` regardless of payload;
  - on **edit**, keep the current value unless `aktif` is explicitly sent.
- `_question_to_dict` already returns `aktif`; keep it for compatibility.

### 7.3 JS

- `admin_questions.js`
  - drop the `toggle-status` branch and the `aktif` radios from `collect()`;
  - new branch: `toggle-criterion` → PATCH
    `/api/v1/core/factors/<factor_key>/` with the next type, optimistically
    update every switch in rows sharing the same `factor_key`, roll back and
    show an error message on failure;
  - create payload omits `aktif` (server forces true); edit payload preserves
    the row's existing value.
- `questions-data` JSON gains `criterion_type` and `factor_key`.

### 7.4 Scoring integration

- `parameters.get_factor_directions() -> dict[str, str]`.
- `scoring.compute_saw_score(..., directions=None)`: when omitted, load from
  `get_factor_directions()`; build criteria types from it; fall back to
  `FACTOR_DIRECTIONS` for any missing key.
- `scoring.assess_student` passes nothing (default loader) so assessment results
  follow the toggle. Pure tests pass `directions` explicitly.
- No caching of the direction map across requests — one small query per scoring
  call is acceptable; avoid stale directions after a chip change.

---

## 8. Tests

Run with a local database override (see §10). Baseline: 3 failures + 1 error in
`apps.projects.tests` are pre-existing and must not be attributed to this work.

### 8.1 `apps/analysis/tests/test_mining.py` (pytest, pure)

- weights sum to 1, keys exactly `saw.RISK_FACTORS`
- synthetic 150-row frame where `financial_stress` and `sleep_hours` dominate →
  they get the top two importances/weights
- α rules: n=20 → 0.0, n=60 → 0.3, n=150 → 0.5; explicit α wins
- determinism: two calls → identical `weights_final`
- direction conflict: invert a feature's relationship → `DIRECTION_CONFLICT`
  warning + halved importance
- degenerate target → `INSUFFICIENT_SIGNAL` + expert fallback
- `recompute_final_weights` matches training output and is idempotent
- profile: missing/out-of-range counts and preview capped at 50 rows

### 8.2 `apps/analysis/tests/test_mining_api.py` (Django `TestCase`)

- anonymous/non-staff → 401/403 (DRF `IsAdminUser`)
- upload rejects non-CSV, oversized, empty files; accepts BOM CSV
- upload stores profile + preview and returns counts
- train creates exactly one inactive `ParameterSPK`, sets `dataset` and
  `model_report`, leaves the previous active version untouched
- expert-weights PATCH: rejects wrong keys/negative values, recomputes and
  renormalizes, appends one edit-log entry
- activate: exactly one active row, cache invalidated
- delete removes the stored file

### 8.3 `apps/core/tests.py` additions

- `test_kriteria_chip_per_faktor`: two questions share `sleep_hours`, PATCH the
  factor, both rows render the new type
- `test_pertanyaan_baru_selalu_aktif`: POST with `aktif=false` still creates
  `is_active=True`
- `test_symptom_tanpa_chip`: symptom row shows the static badge
- page access control for `admin_data_mining` (guest → login redirect)

### 8.4 Legacy compatibility (`apps/analysis/tests/test_legacy_parameters.py`)

- a row with `model_report={}`, `model_name=None` still loads through
  `get_active_parameters()`, scores through `scoring.assess_student()` exactly
  as before, and serializes as `is_legacy=True`
- the data migration labels pre-existing rows `legacy` and leaves their
  `weights_data` / `weights_final` / `method` untouched
- malformed `weights_final` (missing factor, negative, all zero, non-numeric)
  → expert fallback + `INVALID_ACTIVE_PARAMS`, no exception
- expert-weights PATCH on a legacy row uses its stored `weights_data` + `alpha`,
  renormalizes, appends one edit-log entry, and keeps `is_legacy=True`
- activating an RF version deactivates the legacy row but does not modify any of
  its fields; re-activating the legacy row restores the previous scoring output

---

## 9. Docs

- `CHANGELOG.md`: primary model switch to Random Forest, Pearson/OLS now
  report-only, `weights_final` values change, existing versions not comparable,
  cost/benefit moves to `FactorSetting`, new endpoints, new admin page. State the
  cutoff explicitly: versions before the first RF version are valid for scoring
  but not comparable for reporting, because `weights_data` came from Pearson
  correlation.
- `docs/CONTRACT.md`: add the new API surface and the `FactorSetting` ownership
  note (`/api/v1/core/factors/<factor>/` and `/api/v1/analysis/mining/...`), plus
  the `model_name` / `is_legacy` rule and `INVALID_ACTIVE_PARAMS` fallback.
- `apps/analysis/README.md`: update the module map (`preprocessing.py`,
  `mining.py`), the `train_spk` flags, and the report shape.
- `docs/audit_saw.md`: mark the weighting item as resolved by RF; keep the
  `map_answers` duplicate-factor note open.

---

## 10. Verification

```powershell
$env:DATABASE_URL="sqlite:///:memory:"
venv\Scripts\python.exe manage.py check
venv\Scripts\python.exe manage.py migrate
venv\Scripts\python.exe -m pytest -q
venv\Scripts\python.exe manage.py test apps.core.tests apps.analysis
venv\Scripts\python.exe manage.py tailwind build
```

Manual pass:

1. `/portal/admin/data-mining/` as staff: upload a CSV → chips + preview appear.
2. Train → inactive version with importances/comparators/metrics.
3. Edit expert weights → final weights change, sum stays 1.
4. Activate → `/assessment/` uses the new weights.
5. `/portal/admin/pertanyaan/`: toggle cost/benefit on a shared factor → all
   rows update; add a question without a status control → active; assessment
   score direction changes accordingly.
6. Non-staff users get redirected/403 on every new endpoint.
7. With a legacy version active, reload `/portal/admin/data-mining/`: it renders
   as `Legacy`, shows stored metrics only, and still scores `/assessment/` before
   any RF version is activated. Activate the RF version → legacy row deactivates
   but its fields are unchanged; re-activate legacy → previous scores return.

Note: `.env` points `DATABASE_URL` at Supabase and `analysis.0002` fails on a
fresh PostgreSQL/Supabase database (`bigint` → `uuid`). Use SQLite for local
verification; migrations on the existing remote DB are a separate deploy step.

---

## 11. Risks / notes

1. **Duplicate factor answers.** `apps/analysis/views.py:135` does
   `factors[key] = number`; the seeded `q01`–`q03` all map to `sleep_hours`, so
   only the last answer survives. This is a pre-existing scoring bug. It becomes
   more visible once direction is configurable. Recommend a separate change
   (aggregate by mean or sum) because fixing it changes assessment scores.
2. **CSV schema drift.** Training requires the six factors + `anxiety_score`.
   Missing target → 400 with a clear message; extra columns are reported but
   ignored.
3. **Small samples.** Under 30 valid rows the pipeline still saves expert-only
   weights with `INSUFFICIENT_DATA`; the UI must not pretend a model was trained.
4. **Synchronous training.** A very large CSV can tie up a worker. The 10 MB cap
   and `n_estimators` limit bound this; moving to Celery is a later change.
5. **Media settings.** `MEDIA_URL = "media/"` has no leading slash. The admin
   page never links to raw media (previews come from JSON), so no change needed.
6. **Contract sign-off.** New endpoints and the changed `train_spk` output touch
   `docs/CONTRACT.md`; cross-owner sign-off is required by that document.
7. **Legacy mislabeling.** Adding `model_name` with a `"random_forest"` default
   would retroactively claim every old version is an RF result. The field is
   nullable and the data migration labels old rows `legacy`; `is_legacy` is
   derived, never stored. Without this, the report is silently wrong.
8. **Loader trusts its input.** `get_active_parameters()` currently accepts any
   `weights_final` and `scoring` silently uses `0.0` for missing factors. The
   validation added in §4.4 is required before old rows and hand-edited rows can
   be considered safe.
9. **No pre-activation comparison.** Deferred by decision. The admin sees only
   the candidate's training metrics, not how today's student categories would
   change. Rollback exists but is reactive; document this limitation.

---

## 12. Suggested order

1. Models + migration (`FactorSetting`, `MiningDataset`, `ParameterSPK` fields)
   and the legacy data migration — `model_name` nullable, existing rows labelled
   `legacy` before anything else reads it.
2. `parameters.get_active_parameters()` validation + legacy serialization +
   `test_legacy_parameters.py`.
3. `preprocessing.py` + `mining.py` + unit tests (pure, fast feedback).
4. Refactor `train_spk` to the service.
5. Mining API endpoints + API tests.
6. Admin page view/template/JS/sidebar + Tailwind build.
7. Cost/benefit chip (template, API, JS, scoring wiring) + core tests.
8. Docs + full verification pass.

---

## 13. Acceptance criteria

- [ ] `train_spk` and the admin page produce identical weights for the same CSV.
- [ ] `weights_data` comes from Random Forest importances; Pearson and OLS appear
      only in the report.
- [ ] Two training runs on the same file yield identical `weights_final`.
- [ ] Every weight set sums to 1.0 (`±1e-9`) and contains exactly the six factors.
- [ ] Upload → preview → train → edit expert weights → activate works end to end
      in the browser without a page reload losing results.
- [ ] Only one `ParameterSPK` is active after activation.
- [ ] Changing a factor's cost/benefit updates every question row with that
      factor and changes the SAW direction used by `/assessment/`.
- [ ] Newly created questions are always `is_active=True`; the modal has no
      status control.
- [ ] Pre-existing versions are labelled `legacy`, never `random_forest`, and
      keep their original `weights_data` / `weights_final` / `method` values.
- [ ] A legacy version remains activatable and scores identically to before the
      change; activating an RF version modifies none of its fields.
- [ ] Malformed `weights_final` falls back to expert weights with
      `INVALID_ACTIVE_PARAMS`, never a 500 or a zero-weight factor.
- [ ] The admin page renders legacy rows with their stored metrics only, and
      expert-weight edits on those rows keep `is_legacy=True`.
- [ ] No new raw CSS; all new markup uses existing Tailwind tokens; sidebar and
      page match the current portal style in light and dark themes.
