# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]
### Changed
- **V-only category and per-criterion recommendations (breaking change)**: The symptom score `S`, the O1–O3 overrides, and the V×S decision matrix are removed from scoring. V keeps the **seven** risk factors; `stress_level` was removed entirely and is neither a factor nor a recommendation criterion. The category is derived from V only: `RISIKO_TINGGI` (`V > 0.60`), `RISIKO_SEDANG` (`0.35–0.60`), `RISIKO_RENDAH` (`V < 0.35`). Recommendations come from the per-criterion map, scored by the maximum of each alternative's answered criteria: `Belajar`, `Tidur`, `Olahraga`, `Konseling`, `Rekreasi`. A low V with nothing above the threshold returns `Pertahankan`; a medium/high V with nothing above it returns the top alternative with a soft prefix; a high category always includes Konseling. Indonesian texts were rewritten. `AssessmentResult` keeps the legacy `S`/override fields nullable for old rows and adds nullable `alternative_scores`. Existing 7-weight `ParameterSPK` rows remain valid; an 8-weight row that still contains `stress_level` falls back to the seven expert weights with `INVALID_ACTIVE_PARAMS`. Mining datasets use the seven risk factors; a missing or empty factor column fails training clearly. Migration: `analysis.0008_assessmentresult_alternative_scores_and_more`.
- **Assessment fallbacks and coverage warnings (breaking change)**: Questionnaire options are now treated as risk points, normalized against each question's own option scale, and averaged per factor. This fixes the inverted `sleep_hours` / `physical_activity` results. Factors without an answer use the neutral midpoint `r = 0.5` instead of `0.0` and are excluded from dominant factors/recommendations. Missing symptoms are excluded from `S`; when none are measured, `S` is `null`, O2/O3 are skipped, and the decision uses the low-symptom branch. New warning codes (`MISSING_FACTOR`, `FACTOR_FALLBACK`, `MISSING_SYMPTOM`, `NO_SYMPTOM_DATA`, `NO_QUESTIONS_FOR_FACTOR`, `UNMAPPED_QUESTION`, `UNKNOWN_FACTOR`, `QUESTION_WITHOUT_OPTIONS`, `WEIGHTS_NOT_NORMALIZED`) are returned in the assessment payload. The result page and admin dashboard show "tidak diukur" / "Belum terukur" instead of fabricated `0` values.

- **Deployment target**: Primary production setup is a Debian laptop/server with SQLite, gunicorn, systemd (`deploy/saw-dss.service`), nginx (`deploy/nginx.conf`), and `deploy/deploy.sh`. EC2/PostgreSQL and Render remain documented alternatives.
- **Branch configuration**: `main` is the deployment branch and reads configuration only from the process environment supplied by systemd's `EnvironmentFile`; `dev` is the local testing branch and reads the gitignored root `.env`. Local development on `main` uses `saw_dss/settings_local.py`. Never merge development settings into production.
- **Testing setup**: `pytest` now collects all app tests (`apps/analysis/tests/` plus `apps/core/tests.py` and `apps/projects/tests.py`). `saw_dss.test_settings` enables `DEBUG` so plain-HTTP test requests are not redirected by production security settings.
- **SAW normalization (breaking change)**: Changed from notebook-style normalization to fixed-range normalization per Opsi B implementation. Benefit criteria: `(x - min) / (max - min)`. Cost criteria: `(max - x) / (max - min)`. Results are clipped to [0,1]. Degenerate cases (all equal) return 0.0 for all alternatives.
- **SAW scope (Opsi B)**: SAW computes score V from 7 risk factors: `study_hours`, `academic_performance`, `sleep_hours`, `physical_activity`, `burnout_score`, `financial_stress`, `family_expectation`. `burnout_score` is also used as a predictor in the Random Forest weighting step. `anxiety_score` remains a recommendation input; `stress_level` is no longer used. The old S decision matrix and safety overrides were removed by the V-only refactor above.
- **Column naming**: `study_hours_per_day` is now canonically `study_hours` across SAW, mining, expert weights, labels, and assessment questions. Old datasets using `study_hours_per_day` are accepted through a legacy alias; old saved parameters are migrated with `burnout_score` weight 0 until retrained.

### Added
- **Turudulu deploy variant**: `deploy/deploy-turudulu.sh` loads `/etc/turudulu.env`, runs management commands as the `turudulu.service` user, collects static files, restarts the unit, and can purge Cloudflare after a deploy.
- **Health endpoint**: `/health` and `/health/` return `{"status": "ok"}` for proxy and service checks without touching the database.
- **Local development workflow**: `dev.sh`, `.env.example`, and local SQLite defaults for running the app without production configuration.
- **ParameterSPK model**: Versioned parameters for data-driven weights, thresholds, and validation metrics. Only one version active at a time.
- **Symptom status computation**: S = (normalized_anxiety + normalized_burnout + normalized_stress)/3 with configurable scales.
- **Decision matrix**: V x S categorization with safety overrides (O1 self_harm_flag, O2 anxiety_score >= 15, O3 S >= 0.80).
- **Dominant factors**: Identification of top contributing risk factors.
- **Rule-based recommendations**: Configurable recommendation rules based on decision category and dominant factors.
- **Mining/training infrastructure**: `train_spk` management command for computing data-driven weights from historical data.
- **Extended SAW output**: V, per-factor contributions, dominant factors, S, decision category, overrides, parameter version.
- **Safety overrides**: Hard override for critical safety cases resulting in TINDAK_LANJUT_SEGERA.

### Fixed
- **Admin feedback list**: The review page now renders the converted display rows (`items`) instead of raw model objects, so names, categories, satisfaction, timestamps, and messages appear correctly.
- **Admin dashboard detail modal**: Rebuilt the question-score and SAW factor tables without chaining `Element.append()` (which returns `undefined`), added separate render-error handling and explicit HTTP/JSON error messages, and cache-busted the dashboard script URL in DEBUG so browsers stop running a stale copy after JS changes.

### Removed
- Empty `tests/test1.py` placeholder; tests live in each app's `tests.py` / `tests/` package.
- Duplicate `docs/system_design_logic.md` (identical to `docs/design_plan.md`).
- Superseded issue notes in `docs/asses_output_issue.md`; `IMPL_PLAN.md` is the single plan of record.
