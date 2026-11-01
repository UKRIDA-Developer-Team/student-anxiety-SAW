"""
Mining service for Random Forest weighting.
Pure module - no Django imports.
"""
from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

from apps.analysis.services import saw

MINING_TARGET = "anxiety_score"
RANDOM_STATE = 42
FEATURES = list(saw.RISK_FACTORS)
DEFAULT_N_ESTIMATORS = 400


FACTOR_DIRECTIONS_FALLBACK = {
    "study_hours_per_day": "benefit",
    "academic_performance": "cost",
    "sleep_hours": "cost",
    "physical_activity": "cost",
    "financial_stress": "benefit",
    "family_expectation": "benefit",
}


def _get_theory_direction(factor: str, factor_directions=None):
    if factor_directions and factor in factor_directions:
        return factor_directions[factor]
    return FACTOR_DIRECTIONS_FALLBACK.get(factor, "benefit")


def recompute_final_weights(weights_data: Dict[str, float], weights_expert: Dict[str, float], alpha: float) -> Dict[str, float]:
    """Shared formula for blending weights."""
    weights_final = {}
    for k in FEATURES:
        w_data = float(weights_data.get(k, weights_expert.get(k, 0.0)))
        w_expert = float(weights_expert.get(k, 0.0))
        w = float(alpha) * w_data + (1.0 - float(alpha)) * w_expert
        weights_final[k] = w
    total = sum(weights_final.values())
    if total > 0:
        weights_final = {k: v / total for k, v in weights_final.items()}
    else:
        # Fallback to expert
        total_e = sum(weights_expert.values()) or 1.0
        weights_final = {k: float(weights_expert.get(k, 0.0)) / total_e for k in FEATURES}
    return weights_final


def train_weights(frame, expert_weights=None, alpha=None, n_estimators=DEFAULT_N_ESTIMATORS, factor_directions=None) -> Dict[str, Any]:
    if expert_weights is None:
        from apps.analysis.services.parameters import EXPERT_WEIGHTS
        expert_weights = dict(EXPERT_WEIGHTS)
    else:
        expert_weights = dict(expert_weights)

    warnings = []
    df = frame.copy()

    # Drop rows with missing/non-numeric target
    if MINING_TARGET not in df.columns:
        raise ValueError("MISSING_TARGET")

    # Convert to numeric where possible
    df[MINING_TARGET] = pd.to_numeric(df[MINING_TARGET], errors="coerce")
    df = df.dropna(subset=[MINING_TARGET])

    # Handle factors - median impute remaining gaps, drop if > 2 missing
    for feat in FEATURES:
        if feat not in df.columns:
            df[feat] = np.nan

    missing_count = df[FEATURES].isna().sum(axis=1)
    df = df[missing_count <= 2].copy()

    # Median impute
    for feat in FEATURES:
        if df[feat].isna().sum() > 0:
            median_val = df[feat].median()
            if pd.isna(median_val):
                median_val = 0.0
            df[feat] = df[feat].fillna(median_val)

    # Convert factors to numeric
    for feat in FEATURES:
        df[feat] = pd.to_numeric(df[feat], errors="coerce").fillna(0.0)

    n_valid = int(len(df))
    rows_in = len(frame)
    rows_used = n_valid
    dropped = max(0, rows_in - rows_used)

    if n_valid < 30:
        warnings.append("INSUFFICIENT_DATA")
    if n_valid < 100:
        warnings.append("SMALL_SAMPLE")

    # Determine alpha
    if alpha is None:
        if n_valid >= 100:
            alpha_used = 0.5
        elif n_valid >= 30:
            alpha_used = 0.3
        else:
            alpha_used = 0.0
    else:
        alpha_used = float(alpha)

    # Normalize features with fixed ranges
    X_norm = pd.DataFrame(index=df.index)
    for feat in FEATURES:
        ctype = _get_theory_direction(feat, factor_directions)
        raw_vals = df[feat].values
        # Use saw.normalize with fixed range
        norm_vals = saw.normalize(raw_vals, ctype, use_fixed_range=True)
        X_norm[feat] = norm_vals

    y = df[MINING_TARGET].values.astype(float)

    weights_data = {k: float(expert_weights.get(k, 0.0)) for k in FEATURES}
    feature_importances = {k: 0.0 for k in FEATURES}
    permutation_importance = {k: 0.0 for k in FEATURES}
    method_result = "random_forest"

    if alpha_used == 0.0 or n_valid < 30:
        # Expert only
        weights_data = {k: float(expert_weights.get(k, 0.0)) for k in FEATURES}
        total_wd = sum(weights_data.values()) or 1.0
        weights_data = {k: v / total_wd for k, v in weights_data.items()}
        feature_importances = dict(weights_data)
        permutation_importance = dict(weights_data)
    else:
        try:
            rf = RandomForestRegressor(
                n_estimators=int(n_estimators),
                min_samples_leaf=max(1, n_valid // 100),
                random_state=RANDOM_STATE,
                n_jobs=-1,
            )
            rf.fit(X_norm[FEATURES].values, y)
            importances = rf.feature_importances_
            if importances.sum() == 0:
                weights_data = {k: float(expert_weights.get(k, 0.0)) for k in FEATURES}
                total_wd = sum(weights_data.values()) or 1.0
                weights_data = {k: v / total_wd for k, v in weights_data.items()}
                feature_importances = dict(weights_data)
                permutation_importance = dict(weights_data)
                warnings.append("INSUFFICIENT_SIGNAL")
                method_result = "random_forest_fallback_no_signal"
            else:
                for i, feat in enumerate(FEATURES):
                    feature_importances[feat] = float(importances[i])
                # Normalize
                total_imp = sum(feature_importances.values())
                weights_data = {k: feature_importances[k] / total_imp for k in FEATURES}
                # Permutation importance on holdout
                try:
                    from sklearn.inspection import permutation_importance as perm_imp

                    X_train, X_test, y_train, y_test = train_test_split(
                        X_norm[FEATURES].values, y, test_size=0.30, random_state=RANDOM_STATE
                    )
                    rf_hold = RandomForestRegressor(
                        n_estimators=int(n_estimators),
                        min_samples_leaf=max(1, n_valid // 100),
                        random_state=RANDOM_STATE,
                        n_jobs=-1,
                    )
                    rf_hold.fit(X_train, y_train)
                    perm = perm_imp(rf_hold, X_test, y_test, n_repeats=10, random_state=RANDOM_STATE)
                    perm_means = perm.importances_mean
                    for i, feat in enumerate(FEATURES):
                        permutation_importance[feat] = float(max(0.0, perm_means[i]))
                    # Normalize permutation importance for reporting
                    total_perm = sum(permutation_importance.values())
                    if total_perm > 0:
                        permutation_importance = {k: permutation_importance[k] / total_perm for k in FEATURES}
                    else:
                        permutation_importance = dict(weights_data)
                except Exception:
                    permutation_importance = dict(weights_data)
        except Exception as e:
            weights_data = {k: float(expert_weights.get(k, 0.0)) for k in FEATURES}
            total_wd = sum(weights_data.values()) or 1.0
            weights_data = {k: v / total_wd for k, v in weights_data.items()}
            feature_importances = dict(weights_data)
            permutation_importance = dict(weights_data)
            warnings.append(f"WEIGHT_COMPUTE_ERROR:{e}")

    # Direction check
    try:
        # Pearson for direction
        for feat in FEATURES:
            try:
                corr = df[feat].corr(df[MINING_TARGET])
                if pd.isna(corr):
                    corr = 0.0
                theory_dir = _get_theory_direction(feat, factor_directions)
                # For benefit, we expect positive correlation with anxiety? Or just check sign consistency
                # The plan says: if sign(Pearson) or sign(OLS β) contradicts theory, halve importance
                # For our factors, theory directions are as given; we'll apply if contradiction
                # Simple rule: if theory says benefit and corr < 0, or cost and corr > 0, halve
                contradicts = False
                if theory_dir == "benefit" and corr < -1e-9:
                    contradicts = True
                if theory_dir == "cost" and corr > 1e-9:
                    contradicts = True
                if contradicts:
                    feature_importances[feat] = feature_importances.get(feat, 0.0) * 0.5
                    weights_data[feat] = weights_data.get(feat, 0.0) * 0.5
                    warnings.append(f"DIRECTION_CONFLICT:{feat}")
            except Exception:
                continue
        # Renormalize after halving
        total_wd2 = sum(weights_data.values())
        if total_wd2 > 0:
            weights_data = {k: weights_data[k] / total_wd2 for k in FEATURES}
        total_fi2 = sum(feature_importances.values())
        if total_fi2 > 0:
            feature_importances = {k: feature_importances[k] / total_fi2 for k in FEATURES}
    except Exception:
        pass

    # Blend
    weights_final = recompute_final_weights(weights_data, expert_weights, alpha_used)

    # Validation
    metrics = {}
    comparisons = {}
    try:
        X_train, X_test, y_train, y_test = train_test_split(X_norm[FEATURES].values, y, test_size=0.30, random_state=RANDOM_STATE)
        # RF
        rf_m = RandomForestRegressor(
            n_estimators=int(n_estimators),
            min_samples_leaf=max(1, n_valid // 100),
            random_state=RANDOM_STATE,
            n_jobs=-1,
        )
        rf_m.fit(X_train, y_train)
        y_pred_rf = rf_m.predict(X_test)
        metrics["random_forest"] = {
            "r2": float(r2_score(y_test, y_pred_rf)),
            "mae": float(mean_absolute_error(y_test, y_pred_rf)),
            "rmse": float(np.sqrt(mean_squared_error(y_test, y_pred_rf))),
        }
        # OLS
        try:
            # Standardize features
            X_train_std = (X_train - X_train.mean(axis=0)) / (X_train.std(axis=0) + 1e-12)
            X_test_std = (X_test - X_train.mean(axis=0)) / (X_train.std(axis=0) + 1e-12)
            ols = LinearRegression()
            ols.fit(X_train_std, y_train)
            y_pred_ols = ols.predict(X_test_std)
            metrics["ols"] = {
                "r2": float(r2_score(y_test, y_pred_ols)),
                "mae": float(mean_absolute_error(y_test, y_pred_ols)),
                "rmse": float(np.sqrt(mean_squared_error(y_test, y_pred_ols))),
            }
            # OLS weights
            betas = np.abs(ols.coef_)
            if betas.sum() > 0:
                ols_weights = {FEATURES[i]: float(betas[i] / betas.sum()) for i in range(len(FEATURES))}
            else:
                ols_weights = dict(weights_data)
            comparisons["ols"] = {"weights": ols_weights, "beta": {FEATURES[i]: float(ols.coef_[i]) for i in range(len(FEATURES))}}
        except Exception:
            comparisons["ols"] = {"weights": dict(weights_data), "beta": {k: 0.0 for k in FEATURES}}
            metrics["ols"] = {"r2": 0.0, "mae": 0.0, "rmse": 0.0}
    except Exception:
        metrics["random_forest"] = {"r2": 0.0, "mae": 0.0, "rmse": 0.0}
        metrics["ols"] = {"r2": 0.0, "mae": 0.0, "rmse": 0.0}

    # Pearson comparisons
    try:
        pearson_weights = {}
        pearson_r = {}
        for feat in FEATURES:
            try:
                corr = df[feat].corr(df[MINING_TARGET])
                if pd.isna(corr):
                    corr = 0.0
                pearson_r[feat] = float(corr)
                pearson_weights[feat] = float(abs(corr))
            except Exception:
                pearson_r[feat] = 0.0
                pearson_weights[feat] = 0.0
        total_pw = sum(pearson_weights.values())
        if total_pw > 0:
            pearson_weights = {k: pearson_weights[k] / total_pw for k in FEATURES}
        else:
            pearson_weights = dict(weights_data)
        comparisons["pearson"] = {"weights": pearson_weights, "r": pearson_r}
    except Exception:
        comparisons["pearson"] = {"weights": dict(weights_data), "r": {k: 0.0 for k in FEATURES}}

    # Spearman between V (computed with weights_final on holdout features) and anxiety_score
    try:
        X_train, X_test, y_train, y_test = train_test_split(X_norm[FEATURES].values, y, test_size=0.30, random_state=RANDOM_STATE)
        # Compute V for test set
        V_list = []
        for i in range(len(X_test)):
            V = 0.0
            for j, feat in enumerate(FEATURES):
                ctype = _get_theory_direction(feat, factor_directions)
                # X_test is normalized; compute weighted sum
                r_ij = X_test[i, j]
                V += weights_final[feat] * r_ij
            V_list.append(V)
        rho, p_val = stats.spearmanr(V_list, y_test)
        if np.isnan(rho):
            rho = 0.0
        if np.isnan(p_val):
            p_val = 1.0
        metrics["spearman_v_anxiety"] = {"rho": float(rho), "p_value": float(p_val)}
        if float(rho) < 0.30 or float(p_val) >= 0.05:
            warnings.append("WEAK_VALIDITY")
    except Exception:
        metrics["spearman_v_anxiety"] = {"rho": 0.0, "p_value": 1.0}

    # Sensitivity
    try:
        X_train, X_test, y_train, y_test = train_test_split(X_norm[FEATURES].values, y, test_size=0.30, random_state=RANDOM_STATE)
        # Base ranking
        def compute_ranking(weights):
            scores = []
            for i in range(len(X_test)):
                V = 0.0
                for j, feat in enumerate(FEATURES):
                    V += weights[feat] * X_test[i, j]
                scores.append(V)
            # Get ranks (higher score = better rank? Or just for correlation)
            ranks = stats.rankdata(scores)
            return ranks

        base_ranks = compute_ranking(weights_final)
        min_corr = 1.0
        for feat in FEATURES:
            for delta in [-0.10, 0.10]:
                w2 = dict(weights_final)
                w2[feat] = max(0.0, w2[feat] + delta)
                # Renormalize
                total_w2 = sum(w2.values())
                if total_w2 > 0:
                    w2 = {k: w2[k] / total_w2 for k in FEATURES}
                else:
                    continue
                r2 = compute_ranking(w2)
                try:
                    corr_r, _ = stats.spearmanr(base_ranks, r2)
                    if np.isnan(corr_r):
                        corr_r = 0.0
                    if corr_r < min_corr:
                        min_corr = corr_r
                except Exception:
                    pass
        metrics["sensitivity_min_rank_corr"] = float(min_corr)
        if min_corr < 0.90:
            warnings.append("SENSITIVE_WEIGHTS")
    except Exception:
        metrics["sensitivity_min_rank_corr"] = 1.0

    report = {
        "model": "random_forest",
        "n_valid": n_valid,
        "alpha": float(alpha_used),
        "weights_data": {k: float(weights_data[k]) for k in FEATURES},
        "weights_expert": {k: float(expert_weights.get(k, 0.0)) for k in FEATURES},
        "weights_final": {k: float(weights_final[k]) for k in FEATURES},
        "feature_importances": {k: float(feature_importances[k]) for k in FEATURES},
        "permutation_importance": {k: float(permutation_importance[k]) for k in FEATURES},
        "comparisons": {
            "pearson": comparisons.get("pearson", {"weights": {k: 0.0 for k in FEATURES}, "r": {k: 0.0 for k in FEATURES}}),
            "ols": comparisons.get("ols", {"weights": {k: 0.0 for k in FEATURES}, "beta": {k: 0.0 for k in FEATURES}}),
        },
        "metrics": metrics,
        "warnings": list(set(warnings)),
        "range": {"rows_in": int(rows_in), "rows_used": int(rows_used), "dropped": int(dropped)},
    }
    return report
