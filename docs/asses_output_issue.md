# Assessment Output — Issue Summary and Fix Plan

Status: investigation complete, implementation deferred
Scope: student assessment output (`/result/<run_id>/`) and the scoring pipeline behind it
Related files:

- `apps/analysis/views.py`
- `apps/analysis/services/scoring.py`
- `apps/analysis/services/parameters.py`
- `apps/analysis/services/saw.py`
- `apps/analysis/services/decision.py`
- `apps/analysis/services/recommendations.py`
- `static/js/result.js`
- `apps/core/migrations/0002_seed_questions.py`
- `apps/core/dashboard_data.py`

## Summary

The result page does not show dummy or placeholder results: its numbers come from the real
assessment pipeline and the stored/session result. However, the scoring configuration is still
mostly hardcoded, and the current question bank is incomplete. As a result, some displayed
factors, symptom scores, categories, and recommendations are based on default values rather than
answers the respondent actually gave.

## Current output flow

1. The assessment form loads active questions from `QuestionSection` / `Question` /
   `QuestionOption`.
2. `static/js/assessment.js` submits `{ answers: { question_code: value } }` to
   `/api/v1/analysis/assess/`.
3. `map_answers()` converts answers into `factors` and `symptoms` using each question's
   `factor_key`.
4. `scoring.assess_student()` computes SAW (`V`), symptom status (`S`), the decision category,
   dominant factors, and recommendations.
5. The result is persisted to `AssessmentResult` and stored in the session.
6. `/api/v1/analysis/results/public/<run_id>/` reads the result from the session and returns it.
7. `static/js/result.js` renders V, S, symptom scores, factor scores/contributions,
   recommendations, and warnings.

## Key findings

### 1. Hardcoded scoring configuration

| Item | Location | Current state |
| --- | --- | --- |
| Expert weights | `parameters.py:16-24` | Hardcoded fallback, explicitly temporary; should be replaced with AHP results. |
| Default thresholds | `parameters.py:30-36` | Hardcoded and duplicated in `decision.py`. |
| Criterion ranges | `saw.py:36-46` | Hardcoded fixed ranges. |
| Symptom scales | `parameters.py:39-43` | Hardcoded and duplicated in `scoring.py` and `decision.py`. |
| Risk factor list | `saw.py:13-21` | Hardcoded seven-factor list. |
| Factor directions | `scoring.py:12-20`, `mining.py:24-32` | Hardcoded fallback, partly overridable by `FactorSetting`. |
| Decision matrix | `decision.py:13-20` | Fully hardcoded. |
| O2 override | `decision.py:116` | Hardcoded `anxiety_score >= 15`. |
| Recommendation rules/text | `recommendations.py:9-28` | Fully hardcoded. `RecommendationGroup` is used for project runs, not student assessment. |
| Category labels | `recommendations.py:31-37` | Hardcoded display labels. |
| Dashboard labels / max score | `dashboard_data.py:18`, `57-66` | Hardcoded `MAX_SKOR = 21` and factor labels. |
| Result-page symptom labels | `result.js:11-15` | Hardcoded display labels. |

`docs/design_plan.md` expects weights, thresholds, and ranges to live in configuration rather than
code. That is not yet true for the items above.

### 2. No active parameter version

The local database currently has no active `ParameterSPK`. Every assessment therefore uses the
hardcoded expert fallback and records the warning `NO_ACTIVE_PARAMS`.

### 3. Question bank is incomplete

The seeded question bank (`0002_seed_questions.py`) contains only five questions, all of type
`factor`:

- `sleep_hours`: 3 questions
- `physical_activity`: 1 question
- `study_hours`: 1 question

There are no questions for:

- `academic_performance`
- `burnout_score`
- `financial_stress`
- `family_expectation`

There are also no `symptom` questions, so `symptoms` is empty and `S` is always `0.0`. This:

- makes the result-page symptom section show all zeros;
- makes the dashboard show anxiety score `0 / 21`;
- makes O2/O3 safety overrides unreachable;
- prevents the decision matrix's "symptom high" branches from being selected.

### 4. Multiple questions per factor overwrite each other

`map_answers()` assigns:

```python
factors[key] = number
```

For `sleep_hours`, q01, q02, and q03 all write to the same key, so only the last answer survives.
There is no averaging, summing, or weighted aggregation.

### 5. Missing factors silently become zero

`run_saw()` defaults missing factor values to `0.0` (`saw.py:118-124`). For **cost** criteria, a
zero value normalizes to `1.0` — the best possible score. In the current database record,
`academic_performance` was never asked, yet it produced `r = 1.0`, became a dominant factor, and
generated an academic-support recommendation.

For **benefit** criteria, missing values normalize to `0.0` and therefore look like the worst
possible score. Neither case warns the respondent that the dimension was not measured.

### 6. Answer scale does not match SAW ranges

Question options are scored `0-3`, but SAW ranges assume real-world units:

- `sleep_hours`: `0-12`
- `physical_activity`: `0-7`
- `study_hours`: `0-12`

An answer of `3` is therefore normalized as if it were three hours or three activity units. In
addition:

- q05 ("screen use before sleep") is mapped to `study_hours`;
- q04 ("how you feel in the morning") is mapped to `physical_activity`.

### 7. Result endpoint depends on session state

`PublicAssessmentResultView` reads from `request.session`, not from `AssessmentResult`. If the
session expires or the link is opened in another browser/device, the result page reports that the
result was not found even though the record exists in the database.

## Impact

- Output can look authoritative while being driven by unanswered factors.
- Recommendations may refer to dimensions the respondent never answered.
- The symptom status and safety overrides cannot work with the current question bank.
- Scores are not comparable across respondents when some questions are missing.
- Configuration changes require code changes, not admin configuration.

## Suggested fix plan

### Phase 1 — Make missing data explicit

- Do not silently replace missing factors with `0.0`.
- Represent unanswered factors as missing/`None`, or exclude them from SAW with a documented
  fallback.
- Add warnings such as `MISSING_FACTOR:<key>` and surface them on the result page.
- Aggregate multiple questions for the same factor with a defined rule (mean of normalized
  answers or admin-configured weights), instead of last-answer-wins.

### Phase 2 — Move scoring configuration into the database

- Store factor ranges, symptom scales, decision thresholds, and override thresholds in
  `ParameterSPK` or a dedicated configuration model.
- Move or derive the decision matrix from configuration.
- Make recommendation text/rules admin-editable, or reuse `RecommendationGroup` for student
  assessments.
- Treat hardcoded values as fallback-only and show a visible warning when fallback is active.

### Phase 3 — Complete and align the question bank

- Add active questions for all seven risk factors.
- Add symptom questions for anxiety, burnout, and stress with defined scales.
- Define how question option values map to factor values, and keep that mapping separate from
  raw units.
- Add validation so a factor can be marked as required before scoring is considered complete.

### Phase 4 — Make results durable and easier to audit

- Read `/api/v1/analysis/results/public/<run_id>/` from `AssessmentResult` (or a dedicated public
  token) instead of session storage.
- Include the parameter version and warnings in the displayed result.
- Add regression tests for:
  - multiple questions per factor;
  - missing factors;
  - zero symptom answers;
  - each decision-matrix branch;
  - override O1/O2/O3;
  - result rendering with and without each section.

## Acceptance criteria for the later fix

- No scoring weight, threshold, range, or decision-matrix value is hardcoded in code.
- The result page never presents an unanswered factor as a measured value.
- The respondent can see when the result is incomplete.
- At least one test covers every decision-matrix branch and every override path.
- The public result link works across sessions and devices.
