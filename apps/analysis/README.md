# apps.analysis — SAW + data mining

Domain package for the student-anxiety decision support system. It contains the
SAW calculation, the Random-Forest weighting pipeline, the decision matrix, and
the persisted assessment/run results.

## Models (`models.py`)

| Model | Purpose |
| --- | --- |
| `Project`, `Criterion`, `Alternative`, `AlternativeCriterionValue` | Admin-configurable SAW workspace for project/manual runs |
| `AnalysisRun` | One SAW execution with `config_snapshot` and JSON `result` |
| `AssessmentResult` | Full student assessment: V, S, factor scores, decision, override, recommendations, parameter version |
| `FactorSetting` | Per-factor benefit/cost direction shared by questions and mining |
| `MiningDataset` | Uploaded CSV, row/column profile, preview, status |
| `ParameterSPK` | Versioned weights/thresholds/metrics; only one row active |

All primary keys are UUIDs.

## Services (`services/`)

| Module | Responsibility |
| --- | --- |
| `saw.py` | Pure SAW: fixed-range normalization (clipped to `[0,1]`), weighted sum, ranking. `RISK_FACTORS` are the seven factors including `burnout_score`; symptoms are separate. |
| `preprocessing.py` | CSV reading, legacy-column aliasing, cleaning/profile helpers |
| `mining.py` | Random-Forest feature importances, expert/data blending by `alpha`, direction checks, validation and sensitivity metrics. Pure computation; callers pass `expert_weights`. |
| `parameters.py` | Loads the active `ParameterSPK` (cached), validates weights, falls back to expert weights with `NO_ACTIVE_PARAMS` / `INVALID_ACTIVE_PARAMS` |
| `scoring.py` | `compute_saw_score()` and `assess_student()`: V, S, dominant factors, decision, recommendations |
| `decision.py` | Symptom status, safety overrides (O1/O2/O3), V×S decision matrix, severity order |
| `recommendations.py` | Rule-based recommendation text for categories and dominant factors |
| `insights.py` | Legacy urgency tertiles and recommendation groups |
| `runner.py` | Orchestrates project runs and persists `AnalysisRun` |

Weights are only applied to the seven risk factors. `anxiety_score`,
`burnout_score`, and `stress_level` form the symptom status `S`
(`burnout_score` is also a risk factor by design). `alpha` comes from the
training report and defaults to 0.0 under 30 valid rows, 0.3 under 100, and 0.5
otherwise.

## Training (`management/commands/train_spk.py`)

```bash
./dev.sh train_spk --csv raw_data/dataSmartCare_Cleaned.csv
./dev.sh train_spk --csv <file> --alpha 0.4 --n-estimators 200
./dev.sh train_spk --csv <file> --dry-run
./dev.sh train_spk --csv <file> --activate
```

The CSV needs a numeric `anxiety_score` target plus the risk-factor columns
(`study_hours`, `academic_performance`, `sleep_hours`, `physical_activity`,
`burnout_score`, `financial_stress`, `family_expectation`). The legacy alias
`study_hours_per_day` is accepted. A version is saved inactive unless
`--activate` is passed; activating it invalidates the parameter cache.

## API (mounted at `/api/v1/analysis/`)

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `assess/` (or `assessment/`) | Score one assessment from question answers |
| GET | `results/public/<run_id>/` | Public result payload for one assessment |
| GET | `analysis/runs/<run_id>/` | Project run detail/status |
| GET | `analysis/runs/<run_id>/results/` | Ranked results for a completed run |
| GET/POST | `mining/datasets/` | List/upload mining datasets |
| GET/DELETE | `mining/datasets/<id>/` | Dataset detail/delete |
| POST | `mining/datasets/<id>/train/` | Start background training |
| GET | `mining/parameters/<id>/` | Parameter version detail |
| PATCH | `mining/parameters/<id>/expert-weights/` | Edit expert weights |
| POST | `mining/parameters/<id>/activate/` | Activate a version |

Project-scoped run endpoints live under `/api/v1/projects/<id>/analysis/`.
Question and factor settings live under `/api/v1/core/`.

## Tests

```bash
pytest apps/analysis
```

Analysis tests are under `apps/analysis/tests/`; core and project tests live in
their app's `tests.py`. See the repository README for the full test command.
