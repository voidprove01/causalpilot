"""Estimator implementations for supported causal study designs.

The estimators are intentionally dependency-free. They are not meant to compete
with statsmodels, DoWhy, EconML, or causallib; they make the workflow executable
and auditable for portfolio/review purposes.
"""

from __future__ import annotations

import math
import random
from statistics import mean, pstdev
from typing import Any

from .models import AnalyticalBaseTable, Estimate


def difference_in_differences(abt: AnalyticalBaseTable, seed: int = 11) -> Estimate:
    treated = [row for row in abt.rows if row[abt.treatment_key] == 1]
    control = [row for row in abt.rows if row[abt.treatment_key] == 0]
    effect = mean(row[abt.outcome_key] for row in treated) - mean(row[abt.outcome_key] for row in control)
    boot_effects = _bootstrap_group_difference(treated, control, abt.outcome_key, seed=seed)
    return Estimate(
        effect=effect,
        ci_low=boot_effects[int(0.025 * len(boot_effects))],
        ci_high=boot_effects[int(0.975 * len(boot_effects))],
        treated_units=len(treated),
        control_units=len(control),
        details={
            "estimator": "difference_in_differences",
            "treated_mean_delta": mean(row[abt.outcome_key] for row in treated),
            "control_mean_delta": mean(row[abt.outcome_key] for row in control),
        },
    )


def experiment_difference_in_means(abt: AnalyticalBaseTable, seed: int = 17) -> Estimate:
    treated = [row for row in abt.rows if row[abt.treatment_key] == 1]
    control = [row for row in abt.rows if row[abt.treatment_key] == 0]
    effect = mean(row[abt.outcome_key] for row in treated) - mean(row[abt.outcome_key] for row in control)
    boot_effects = _bootstrap_group_difference(treated, control, abt.outcome_key, seed=seed)
    return Estimate(
        effect=effect,
        ci_low=boot_effects[int(0.025 * len(boot_effects))],
        ci_high=boot_effects[int(0.975 * len(boot_effects))],
        treated_units=len(treated),
        control_units=len(control),
        details={
            "estimator": "difference_in_means",
            "treated_mean": mean(row[abt.outcome_key] for row in treated),
            "control_mean": mean(row[abt.outcome_key] for row in control),
        },
    )


def regression_adjusted_experiment(abt: AnalyticalBaseTable, seed: int = 41) -> Estimate:
    return _regression_adjusted_effect(abt, "regression_adjusted_experiment", seed)


def regression_adjusted_observational(abt: AnalyticalBaseTable, seed: int = 43) -> Estimate:
    return _regression_adjusted_effect(abt, "regression_adjusted_observational", seed)


def nearest_neighbor_matching(abt: AnalyticalBaseTable, seed: int = 23) -> Estimate:
    treated = [row for row in abt.rows if row[abt.treatment_key] == 1]
    control = [row for row in abt.rows if row[abt.treatment_key] == 0]
    scaled_rows = _with_scaled_covariates(abt.rows, abt.covariate_keys)
    scaled_by_id = {row[abt.unit_key]: row for row in scaled_rows}
    matched_pairs = _match_pairs(treated, control, scaled_by_id, abt)
    effects = [
        treated_row[abt.outcome_key] - control_row[abt.outcome_key]
        for treated_row, control_row in matched_pairs
    ]
    rng = random.Random(seed)
    boot_effects = []
    for _ in range(500):
        sample = [effects[rng.randrange(len(effects))] for _ in effects]
        boot_effects.append(mean(sample))
    boot_effects.sort()
    return Estimate(
        effect=mean(effects),
        ci_low=boot_effects[int(0.025 * len(boot_effects))],
        ci_high=boot_effects[int(0.975 * len(boot_effects))],
        treated_units=len(treated),
        control_units=len({pair[1][abt.unit_key] for pair in matched_pairs}),
        details={
            "estimator": "nearest_neighbor_matching",
            "matched_pairs": len(matched_pairs),
            "mean_match_distance": mean(distance for _, _, distance in _match_pairs_with_distance(treated, control, scaled_by_id, abt)),
        },
    )


def synthetic_control(abt: AnalyticalBaseTable) -> Estimate:
    treated_unit = next(row[abt.unit_key] for row in abt.rows if row[abt.treatment_key] == 1)
    control_units = sorted({row[abt.unit_key] for row in abt.rows if row[abt.unit_key] != treated_unit})
    pre_rows = [row for row in abt.rows if row["post_period"] == 0]
    post_rows = [row for row in abt.rows if row["post_period"] == 1]
    donor_weights = _synthetic_control_weights(pre_rows, treated_unit, control_units, abt)
    post_gaps = []
    for week in sorted({row["week"] for row in post_rows}):
        treated_outcome = next(
            row[abt.outcome_key]
            for row in post_rows
            if row[abt.unit_key] == treated_unit and row["week"] == week
        )
        synthetic_outcome = sum(
            donor_weights[unit]
            * next(
                row[abt.outcome_key]
                for row in post_rows
                if row[abt.unit_key] == unit and row["week"] == week
            )
            for unit in control_units
        )
        post_gaps.append(treated_outcome - synthetic_outcome)
    pre_gaps = _synthetic_control_gaps(pre_rows, treated_unit, control_units, donor_weights, abt)
    pre_sd = pstdev(pre_gaps) or 0.001
    effect = mean(post_gaps)
    margin = 1.96 * pre_sd / math.sqrt(len(post_gaps))
    return Estimate(
        effect=effect,
        ci_low=effect - margin,
        ci_high=effect + margin,
        treated_units=1,
        control_units=len(control_units),
        details={
            "estimator": "synthetic_control",
            "treated_unit": treated_unit,
            "donor_weights": donor_weights,
            "pre_period_rmse": math.sqrt(mean(gap**2 for gap in pre_gaps)),
            "post_periods": len(post_gaps),
        },
    )


def bsts_causal_impact(abt: AnalyticalBaseTable) -> Estimate:
    pre_rows = [row for row in abt.rows if row["post_period"] == 0]
    post_rows = [row for row in abt.rows if row["post_period"] == 1]
    predictors = ["week"] + abt.covariate_keys
    coefficients = _ols(pre_rows, abt.outcome_key, predictors)

    def predict(row: dict[str, Any]) -> float:
        return coefficients[0] + sum(coefficients[index + 1] * float(row[key]) for index, key in enumerate(predictors))

    pre_residuals = [row[abt.outcome_key] - predict(row) for row in pre_rows]
    post_effects = [row[abt.outcome_key] - predict(row) for row in post_rows]
    residual_sd = pstdev(pre_residuals) or 0.001
    effect = mean(post_effects)
    margin = 1.96 * residual_sd / math.sqrt(len(post_effects))
    return Estimate(
        effect=effect,
        ci_low=effect - margin,
        ci_high=effect + margin,
        treated_units=1,
        control_units=len(abt.covariate_keys),
        details={
            "estimator": "bsts_causal_impact",
            "pre_period_residual_sd": residual_sd,
            "post_periods": len(post_effects),
            "coefficients": {
                "intercept": coefficients[0],
                **{key: coefficients[index + 1] for index, key in enumerate(predictors)},
            },
        },
    )


def run_estimator(strategy_name: str, abt: AnalyticalBaseTable) -> Estimate:
    registry = {
        "Difference-in-differences": difference_in_differences,
        "Randomized experiment": experiment_difference_in_means,
        "Regression-adjusted experiment": regression_adjusted_experiment,
        "Regression-adjusted observational": regression_adjusted_observational,
        "Nearest-neighbor matching": nearest_neighbor_matching,
        "Synthetic control": synthetic_control,
        "Bayesian structural time series": bsts_causal_impact,
    }
    if strategy_name not in registry:
        raise ValueError(f"Unsupported estimator strategy: {strategy_name}")
    return registry[strategy_name](abt)


def _bootstrap_group_difference(
    treated: list[dict[str, Any]],
    control: list[dict[str, Any]],
    outcome_key: str,
    seed: int,
) -> list[float]:
    rng = random.Random(seed)
    boot_effects = []
    for _ in range(500):
        sample_treated = [treated[rng.randrange(len(treated))] for _ in treated]
        sample_control = [control[rng.randrange(len(control))] for _ in control]
        boot_effects.append(
            mean(row[outcome_key] for row in sample_treated)
            - mean(row[outcome_key] for row in sample_control)
        )
    return sorted(boot_effects)


def _regression_adjusted_effect(abt: AnalyticalBaseTable, label: str, seed: int) -> Estimate:
    treated = [row for row in abt.rows if row[abt.treatment_key] == 1]
    control = [row for row in abt.rows if row[abt.treatment_key] == 0]
    predictors = [abt.treatment_key] + abt.covariate_keys
    coefficients = _ols(abt.rows, abt.outcome_key, predictors)
    effect = coefficients[1]
    rng = random.Random(seed)
    boot_effects = []
    for _ in range(500):
        sample = [abt.rows[rng.randrange(len(abt.rows))] for _ in abt.rows]
        boot_coefficients = _ols(sample, abt.outcome_key, predictors)
        boot_effects.append(boot_coefficients[1])
    boot_effects.sort()
    return Estimate(
        effect=effect,
        ci_low=boot_effects[int(0.025 * len(boot_effects))],
        ci_high=boot_effects[int(0.975 * len(boot_effects))],
        treated_units=len(treated),
        control_units=len(control),
        details={
            "estimator": label,
            "adjustment_covariates": abt.covariate_keys,
            "coefficients": {
                "intercept": coefficients[0],
                **{key: coefficients[index + 1] for index, key in enumerate(predictors)},
            },
        },
    )


def _with_scaled_covariates(rows: list[dict[str, Any]], covariate_keys: list[str]) -> list[dict[str, Any]]:
    stats = {}
    for key in covariate_keys:
        values = [float(row[key]) for row in rows]
        sd = pstdev(values) or 1
        stats[key] = (mean(values), sd)
    scaled = []
    for row in rows:
        next_row = dict(row)
        for key, (center, sd) in stats.items():
            next_row[f"_scaled_{key}"] = (float(row[key]) - center) / sd
        scaled.append(next_row)
    return scaled


def _match_pairs(
    treated: list[dict[str, Any]],
    control: list[dict[str, Any]],
    scaled_by_id: dict[Any, dict[str, Any]],
    abt: AnalyticalBaseTable,
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    return [
        (treated_row, control_row)
        for treated_row, control_row, _ in _match_pairs_with_distance(treated, control, scaled_by_id, abt)
    ]


def _match_pairs_with_distance(
    treated: list[dict[str, Any]],
    control: list[dict[str, Any]],
    scaled_by_id: dict[Any, dict[str, Any]],
    abt: AnalyticalBaseTable,
) -> list[tuple[dict[str, Any], dict[str, Any], float]]:
    pairs = []
    for treated_row in treated:
        scaled_treated = scaled_by_id[treated_row[abt.unit_key]]
        best_control = min(
            control,
            key=lambda candidate: _distance(scaled_treated, scaled_by_id[candidate[abt.unit_key]], abt.covariate_keys),
        )
        pairs.append(
            (
                treated_row,
                best_control,
                _distance(scaled_treated, scaled_by_id[best_control[abt.unit_key]], abt.covariate_keys),
            )
        )
    return pairs


def _distance(left: dict[str, Any], right: dict[str, Any], covariate_keys: list[str]) -> float:
    return math.sqrt(
        sum((left[f"_scaled_{key}"] - right[f"_scaled_{key}"]) ** 2 for key in covariate_keys)
    )


def _synthetic_control_weights(
    pre_rows: list[dict[str, Any]],
    treated_unit: Any,
    control_units: list[Any],
    abt: AnalyticalBaseTable,
) -> dict[Any, float]:
    treated_series = {
        row["week"]: row[abt.outcome_key]
        for row in pre_rows
        if row[abt.unit_key] == treated_unit
    }
    inverse_errors = {}
    for unit in control_units:
        control_series = {
            row["week"]: row[abt.outcome_key]
            for row in pre_rows
            if row[abt.unit_key] == unit
        }
        shared_weeks = sorted(set(treated_series) & set(control_series))
        rmse = math.sqrt(
            mean((treated_series[week] - control_series[week]) ** 2 for week in shared_weeks)
        )
        inverse_errors[unit] = 1 / ((rmse + 0.001) ** 2)
    total = sum(inverse_errors.values())
    return {unit: value / total for unit, value in inverse_errors.items()}


def _synthetic_control_gaps(
    rows: list[dict[str, Any]],
    treated_unit: Any,
    control_units: list[Any],
    weights: dict[Any, float],
    abt: AnalyticalBaseTable,
) -> list[float]:
    gaps = []
    for week in sorted({row["week"] for row in rows}):
        treated_outcome = next(
            row[abt.outcome_key]
            for row in rows
            if row[abt.unit_key] == treated_unit and row["week"] == week
        )
        synthetic_outcome = sum(
            weights[unit]
            * next(
                row[abt.outcome_key]
                for row in rows
                if row[abt.unit_key] == unit and row["week"] == week
            )
            for unit in control_units
        )
        gaps.append(treated_outcome - synthetic_outcome)
    return gaps


def _ols(rows: list[dict[str, Any]], outcome_key: str, predictors: list[str]) -> list[float]:
    matrix = []
    target = []
    for row in rows:
        matrix.append([1.0] + [float(row[key]) for key in predictors])
        target.append(float(row[outcome_key]))
    p = len(matrix[0])
    xtx = [[0.0 for _ in range(p)] for _ in range(p)]
    xty = [0.0 for _ in range(p)]
    for row, y in zip(matrix, target):
        for i in range(p):
            xty[i] += row[i] * y
            for j in range(p):
                xtx[i][j] += row[i] * row[j]
    for i in range(p):
        xtx[i][i] += 1e-6
    return _solve_linear_system(xtx, xty)


def _solve_linear_system(matrix: list[list[float]], vector: list[float]) -> list[float]:
    n = len(vector)
    augmented = [row[:] + [vector[index]] for index, row in enumerate(matrix)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda row: abs(augmented[row][col]))
        augmented[col], augmented[pivot] = augmented[pivot], augmented[col]
        pivot_value = augmented[col][col] or 1e-9
        augmented[col] = [value / pivot_value for value in augmented[col]]
        for row in range(n):
            if row == col:
                continue
            factor = augmented[row][col]
            augmented[row] = [
                value - factor * augmented[col][idx]
                for idx, value in enumerate(augmented[row])
            ]
    return [row[-1] for row in augmented]
