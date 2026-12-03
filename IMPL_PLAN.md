# Implementation Plan — Remaining Work

Status: core SAW + mining implementation is shipped and the full test suite
passes. This document tracks only outstanding work.
Last updated: 2026-12-03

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
   - Callers (the mining API train path and `train_spk`) must pass
     `factor_directions` from `scoring.get_factor_directions()` so the
     benefit/cost setting actually affects training. They currently do not.
5. **Purity / fallback cleanup**
   - Remove the in-function Django import used to obtain `EXPERT_WEIGHTS`;
     require the caller to pass `expert_weights` (both callers already do).
   - Make the degenerate-target fallback visible in `report["model"]` instead
     of always returning `"random_forest"` (for example
     `"random_forest_fallback_no_signal"`), so the API does not label an
     expert-only fallback as a trained RF model.
6. **`train_spk` cleanup**
   - It now calls `mining.train_weights` once and reuses the report; keep it
     that way.
   - Ensure `model_name="random_forest"` is only stored when the RF model
     actually produced weights (already checked in the current implementation).

---

## 2. Test gaps

The suite currently covers SAW normalization/ranking, insights, JSON payload
safety, and the basic RF weighting path. Add:

### 2.1 `apps/analysis/tests/test_mining.py` (extend)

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

Done (2026-12-03):

- `README.md`, `apps/analysis/README.md`, and `DEPLOYMENT.md` describe the
  current structure, local workflow, deployment targets, and test commands.
- `docs/CONTRACT.md` includes the implemented core/mining/assessment endpoints.
- `docs/audit_saw.md` and `docs/data_profile.md` carry implementation-status
  notes; the duplicate `docs/system_design_logic.md` was removed.

Remaining:

- Cross-owner sign-off on any contract-shape changes added since the original
  agreement.

---

## 4. Verification

```bash
# Full test suite (test_settings, throwaway SQLite)
pytest

# Django test runner alternative
./dev.sh test apps.core.tests apps.projects apps.analysis

# Production checks
DJANGO_DEBUG=False ./.venv/bin/python manage.py check --deploy
./.venv/bin/python manage.py makemigrations --check --dry-run
```

Manual pass:

1. `/portal/admin/data-mining/` as staff: upload a CSV → chips and preview
   appear.
2. Train → inactive version with RF metrics.
3. Edit expert weights → final weights change, sum stays 1.
4. Activate → `/assessment/` uses the new weights.
5. Non-staff users get redirected/403 on every new endpoint/page.
6. With a legacy version active, reload `/portal/admin/data-mining/`: it
   renders as `Legacy`, shows stored metrics only, and still scores
   `/assessment/`. Activate an RF version → legacy deactivates but keeps its
   fields; re-activate legacy → previous scores return.

Note: do not point verification at the deployment database. Use SQLite via
`test_settings` or `saw_dss/settings_local` only.

---

## 5. Open risks

1. **Duplicate factor answers.** `apps/analysis/views.py` overwrites repeated
   factor answers (`factors[key] = number`); seeded `q01`–`q03` all map to
   `sleep_hours`, so only the last answer survives. Pre-existing scoring bug;
   fixing it changes assessment scores and should be a separate change.
2. **CSV schema drift.** Training requires the seven factors + `anxiety_score`.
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
3. Obtain contract sign-off.
4. Run the full verification pass.

---

## 7. Acceptance criteria

- [x] `pytest` discovers and passes all app tests.
- [x] `weights_data` comes from Random Forest importances; expert fallback is
      labelled explicitly.
- [ ] Two training runs on the same file yield identical `weights_final`.
- [x] Every weight set sums to 1.0 (`±1e-9`) and contains exactly the seven
      factors.
- [ ] Upload → preview → train → edit expert weights → activate works end to
      end without losing results on reload.
- [x] Only one `ParameterSPK` is active after activation.
- [x] Pre-existing versions are labelled `legacy`, never `random_forest`, and
      keep their original weights/method values.
- [ ] A legacy version remains activatable and scores identically to before;
      activating an RF version modifies none of its fields.
- [x] Malformed `weights_final` falls back to expert weights with
      `INVALID_ACTIVE_PARAMS`, never a 500 or a zero-weight factor.
