"""Optional EconML estimators for production-grade observational studies."""

from __future__ import annotations

from causal_agent.models import AnalyticalBaseTable, Estimate

from .common import abt_to_dataframe, numeric_covariates, require_module


def run_econml_dml_estimator(abt: AnalyticalBaseTable, random_state: int = 13) -> Estimate:
    """Estimate an ATE with EconML's LinearDML.

    This adapter is intentionally optional. It is suited for cross-sectional or
    experiment data with numeric pre-treatment covariates, where the workflow
    wants a mature nuisance-model based estimator instead of the local toy OLS.
    """

    require_module("econml", "econml")
    require_module("sklearn", "econml")
    import numpy as np
    from econml.dml import LinearDML
    from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor

    covariates = numeric_covariates(abt)
    if not covariates:
        raise ValueError("EconML DML estimator requires at least one numeric pre-treatment covariate.")

    df = abt_to_dataframe(abt)
    y = df[abt.outcome_key].astype(float).to_numpy()
    t = df[abt.treatment_key].astype(float).to_numpy()
    x = df[covariates].astype(float).to_numpy()
    discrete_treatment = set(np.unique(t)).issubset({0.0, 1.0})
    model_t = (
        RandomForestClassifier(n_estimators=100, min_samples_leaf=10, random_state=random_state)
        if discrete_treatment
        else RandomForestRegressor(n_estimators=100, min_samples_leaf=10, random_state=random_state)
    )
    estimator = LinearDML(
        model_y=RandomForestRegressor(n_estimators=100, min_samples_leaf=10, random_state=random_state),
        model_t=model_t,
        discrete_treatment=discrete_treatment,
        random_state=random_state,
    )
    estimator.fit(y, t, X=x)
    effects = estimator.effect(x)
    ate = float(np.mean(effects))
    interval = estimator.ate_interval(x)
    return Estimate(
        effect=ate,
        ci_low=float(interval[0]),
        ci_high=float(interval[1]),
        treated_units=int(np.sum(t == 1)),
        control_units=int(np.sum(t == 0)),
        details={
            "estimator": "econml_linear_dml",
            "integration": "econml",
            "covariates": covariates,
            "discrete_treatment": bool(discrete_treatment),
            "note": "Optional adapter for production-grade nuisance-model estimation.",
        },
    )
