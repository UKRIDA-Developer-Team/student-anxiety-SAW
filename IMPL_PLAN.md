# Implementation Plan — Remaining Work

Status: core implementation shipped; this document tracks only outstanding work.
Last updated: 2026-11-09

Scope owners: Data Mining (weighting pipeline), DSS (SAW consumption),
Frontend/Admin (portal page)

---

## 1. Mining model comparators (incomplete)

File: `apps/analysis/services/mining.py`

The report currently has no OLS comparator. Add:

1. **OLS model (report only)**
   - Fit `LinearRegression` on the same normalized features.
   - Normalize `abs(beta)` to sum 1 and expose it as `comparisons.ols.weights`
     plus raw `comparisons.ols.beta`.
   - Add holdout `r2`, `mae`, `rmse` under `metrics.ols`.
   - Never use OLS for `weights_data`.
2. **Pearson report**
   - Keep the existing direction-check calculation, but also expose the full
     per-factor `abs(r)` map under `comparisons.pearson`.
3. **Report shape**
   - Add the missing `comparisons` block to the returned report:
     ```python
     "comparisons": {
         "pearson": {"weights": {...}, "r": {...}},
         "ols": {"weights": {...}, "beta": {...}},
     },
     "metrics": {
         "random_forest": {...},
         "ols": {...},
         ...
     },
     ```
4. **Direction check**
   - Check both `sign(Pearson)` and `sign(OLS beta)` against the theory
     direction; halve importance on conflict and emit `DIRECTION_CONFLICT:<factor>`.
   - Callers (`api_mining` train path and `train_spk`) must pass
     `factor_directions` from `scoring.get_factor_directions()` so the
     cost/benefit chip actually affects training. Currently they do not.
5. **Purity / fallback cleanup**
   - Remove the in-function Django import used to obtain `EXPERT_WEIGHTS`;
     require the caller to pass `expert_weights` (both current callers already
     do).
   - Make the degenerate-target fallback visible in the report instead of
     always returning `"model": "random_forest"` (for example
     `"method": "random_forest_fallback_no_signal"`), so the API does not label
     an expert-only fallback as a trained RF model.
6. **`train_spk` cleanup**
   - It currently calls `mining.train_weights` twice. Call it once and reuse
     the report for both console output and `model_report`.
   - Ensure `model_name="random_forest"` is only set when the RF model
     actually produced weights.

---

## 2. Tests

### 2.1 `apps/analysis/tests/test_mining.py` (new, pure pytest)

- weights sum to 1 and contain exactly `saw.RISK_FACTORS`
- synthetic 150-row frame where two factors dominate → top two weights match
- alpha rules: n=20 → 0.0, n=60 → 0.3, n=150 → 0.5; explicit alpha wins
- determinism: two calls produce identical `weights_final`
- direction conflict → `DIRECTION_CONFLICT` + halved importance
- direction check uses supplied `factor_directions`
- degenerate target → `INSUFFICIENT_SIGNAL` + expert fallback + fallback
  method label
- `recompute_final_weights` matches training output and is idempotent
- Pearson/OLS comparison maps exist, sum to 1, and OLS metrics are present
- `profile_frame`: missing/out-of-range counts and preview capped at 50 rows

### 2.2 `apps/analysis/tests/test_mining_api.py` (new, Django `TestCase`)

- anonymous/non-staff → 401/403
- upload rejects non-CSV, oversized, and empty files; accepts BOM CSV
- upload stores profile + preview and returns counts
- train creates exactly one inactive `ParameterSPK`, sets `dataset` and
  `model_report`, and leaves the previous active version untouched
  - because training is threaded, invoke `_train_parameter_in_background`
    directly or mock the thread in the test
- expert-weights PATCH rejects wrong keys/negative values, recomputes and
  renormalizes, appends one edit-log entry
- activate leaves exactly one active row and invalidates the cache
- delete removes the stored file

### 2.3 `apps/analysis/tests/test_legacy_parameters.py` (new)

- a row with `model_report={}`, `model_name=None` loads through
  `get_active_parameters()`, scores through `assess_student()`, and serializes
  as `is_legacy=True`
- migration labels pre-existing rows `legacy` and leaves weights/method intact
- malformed `weights_final` (missing factor, negative, all zero, non-numeric)
  → expert fallback + `INVALID_ACTIVE_PARAMS`, no exception
- expert-weights PATCH on a legacy row uses its stored `weights_data` + `alpha`,
  renormalizes, appends one log entry, and keeps `is_legacy=True`
- activating an RF version does not modify the legacy row's fields;
  re-activating the legacy row restores the previous scoring output

---

## 3. Docs

- `CHANGELOG.md`: RF as primary weighting model, Pearson/OLS report-only,
  `weights_final` values changed, existing versions not comparable, cost/benefit
  moved to `FactorSetting`, new endpoints, new admin page. State the cutoff
  explicitly: versions created before the first RF version remain valid for
  scoring but are not comparable for reporting.
- `docs/CONTRACT.md`: add `/api/v1/core/factors/<factor>/` and
  `/api/v1/analysis/mining/...`, the `model_name` / `is_legacy` rule, and the
  `INVALID_ACTIVE_PARAMS` fallback.
- `apps/analysis/README.md`: update the module map (`preprocessing.py`,
  `mining.py`), `train_spk` flags, and the current report shape.
- `docs/audit_saw.md`: mark the weighting item resolved by Random Forest; keep
  the `map_answers` duplicate-factor note open.

---

## 4. Verification

```bash
DATABASE_URL="sqlite:///:memory:" python manage.py check
DATABASE_URL="sqlite:///:memory:" python manage.py migrate
DATABASE_URL="sqlite:///:memory:" python -m pytest -q
DATABASE_URL="sqlite:///:memory:" python manage.py test apps.core.tests apps.analysis
python manage.py tailwind build
```

Manual pass:

1. `/portal/admin/data-mining/` as staff: upload a CSV → chips and preview
   appear.
2. Train → inactive version with RF and OLS importances/comparators/metrics.
3. Edit expert weights → final weights change, sum stays 1.
4. Activate → `/assessment/` uses the new weights.
5. Non-staff users get redirected/403 on every new endpoint/page.
6. With a legacy version active, reload `/portal/admin/data-mining/`: it
   renders as `Legacy`, shows stored metrics only, and still scores
   `/assessment/`. Activate an RF version → legacy deactivates but keeps its
   fields; re-activate legacy → previous scores return.

Note: `.env` points `DATABASE_URL` at Supabase and `analysis.0002` fails on a
fresh PostgreSQL/Supabase database (`bigint` → `uuid`). Use SQLite for local
verification; remote migrations are a separate deploy step.

---

## 5. Open risks

1. **Duplicate factor answers.** `apps/analysis/views.py` overwrites repeated
   factor answers (`factors[key] = number`); seeded `q01`–`q03` all map to
   `sleep_hours`, so only the last answer survives. Pre-existing scoring bug;
   fixing it changes assessment scores and should be a separate change.
2. **CSV schema drift.** Training requires the six factors + `anxiety_score`.
   Missing target → 400; extra columns are reported but ignored.
3. **Small samples.** Under 30 valid rows the pipeline saves expert-only
   weights with `INSUFFICIENT_DATA`; the UI must not pretend a model was
   trained.
4. **Background thread training.** The in-process daemon thread is lost if the
   worker restarts, leaving a row stuck in `training_status="pending"` until
   the UI poll gives up. The 10 MB cap and `n_estimators` bound resource use;
   moving to Celery is a later change.
5. **No pre-activation comparison.** The admin sees only candidate training
   metrics, not how current student categories would change. Rollback exists
   but is reactive; document the limitation.
6. **Contract sign-off.** New endpoints and the changed `train_spk` output touch
   `docs/CONTRACT.md`; cross-owner sign-off is required.

---

## 6. Suggested order

1. Add OLS/Pearson comparison data to `mining.py` and wire directions into
   training callers.
2. Add the missing test files.
3. Update docs.
4. Run the full verification pass.

---

## 7. Acceptance criteria

- [ ] `train_spk` and the admin page produce identical weights for the same CSV.
- [ ] `weights_data` comes from Random Forest importances; Pearson and OLS
      appear only in the report.
- [ ] Two training runs on the same file yield identical `weights_final`.
- [ ] Every weight set sums to 1.0 (`±1e-9`) and contains exactly the six
      factors.
- [ ] Upload → preview → train → edit expert weights → activate works end to
      end without losing results on reload.
- [ ] Only one `ParameterSPK` is active after activation.
- [ ] Pre-existing versions are labelled `legacy`, never `random_forest`, and
      keep their original weights/method values.
- [ ] A legacy version remains activatable and scores identically to before;
      activating an RF version modifies none of its fields.
- [ ] Malformed `weights_final` falls back to expert weights with
      `INVALID_ACTIVE_PARAMS`, never a 500 or a zero-weight factor.
