# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]
### Changed
- **SAW normalization (breaking change)**: Changed from notebook-style normalization to fixed-range normalization per Opsi B implementation. Benefit criteria: `(x - min) / (max - min)`. Cost criteria: `(max - x) / (max - min)`. Results are clipped to [0,1]. Degenerate cases (all equal) return 0.0 for all alternatives.
- **SAW scope (Opsi B)**: SAW now only computes score V from 6 risk factors. Symptoms (anxiety_score, burnout_score, stress_level) are separated into symptom status S and handled by decision matrix with safety overrides.

### Added
- **ParameterSPK model**: Versioned parameters for data-driven weights, thresholds, and validation metrics. Only one version active at a time.
- **Symptom status computation**: S = (normalized_anxiety + normalized_burnout + normalized_stress)/3 with configurable scales.
- **Decision matrix**: V x S categorization with safety overrides (O1 self_harm_flag, O2 anxiety_score >= 15, O3 S >= 0.80).
- **Dominant factors**: Identification of top contributing risk factors.
- **Rule-based recommendations**: Configurable recommendation rules based on decision category and dominant factors.
- **Mining/training infrastructure**: `train_spk` management command for computing data-driven weights from historical data.
- **Extended SAW output**: V, per-factor contributions, dominant factors, S, decision category, overrides, parameter version.
- **Safety overrides**: Hard override for critical safety cases resulting in TINDAK_LANJUT_SEGERA.
