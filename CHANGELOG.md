# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]
### Changed
- **SAW normalization (breaking change)**: Changed from notebook-style normalization to fixed-range normalization per Opsi B implementation. Benefit criteria: `(x - min) / (max - min)`. Cost criteria: `(max - x) / (max - min)`. Results are clipped to [0,1]. Degenerate cases (all equal) return 0.0 for all alternatives.
- **SAW scope (Opsi B)**: SAW computes score V from 7 risk factors: `study_hours`, `academic_performance`, `sleep_hours`, `physical_activity`, `burnout_score`, `financial_stress`, `family_expectation`. `burnout_score` is also used as a predictor in the Random Forest weighting step and remains part of symptom status S. Symptoms (`anxiety_score`, `stress_level`) are handled by the decision matrix with safety overrides.
- **Column naming**: `study_hours_per_day` is now canonically `study_hours` across SAW, mining, expert weights, labels, and assessment questions. Old datasets using `study_hours_per_day` are accepted through a legacy alias; old saved parameters are migrated with `burnout_score` weight 0 until retrained.

### Added
- **ParameterSPK model**: Versioned parameters for data-driven weights, thresholds, and validation metrics. Only one version active at a time.
- **Symptom status computation**: S = (normalized_anxiety + normalized_burnout + normalized_stress)/3 with configurable scales.
- **Decision matrix**: V x S categorization with safety overrides (O1 self_harm_flag, O2 anxiety_score >= 15, O3 S >= 0.80).
- **Dominant factors**: Identification of top contributing risk factors.
- **Rule-based recommendations**: Configurable recommendation rules based on decision category and dominant factors.
- **Mining/training infrastructure**: `train_spk` management command for computing data-driven weights from historical data.
- **Extended SAW output**: V, per-factor contributions, dominant factors, S, decision category, overrides, parameter version.
- **Safety overrides**: Hard override for critical safety cases resulting in TINDAK_LANJUT_SEGERA.
