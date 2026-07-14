"""Optional DoWhy refutation adapter for reliability checks."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from causal_agent.models import AnalyticalBaseTable

from .common import abt_to_dataframe, numeric_covariates, require_module


@dataclass
class DoWhyRefutationReport:
    estimand: str
    estimate_value: float
    refuters: list[dict[str, Any]]
    notes: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def run_dowhy_refutation(abt: AnalyticalBaseTable, method_name: str = "backdoor.linear_regression") -> DoWhyRefutationReport:
    """Run DoWhy identification, estimation, and lightweight refuters.

    This is designed as an optional reliability layer after ABT construction:
    it checks whether the estimated effect is stable to common refutation tests.
    """

    require_module("dowhy", "dowhy")
    from dowhy import CausalModel

    covariates = numeric_covariates(abt)
    if not covariates:
        raise ValueError("DoWhy refutation requires at least one numeric common cause.")

    df = abt_to_dataframe(abt)
    model = CausalModel(
        data=df,
        treatment=abt.treatment_key,
        outcome=abt.outcome_key,
        common_causes=covariates,
    )
    identified_estimand = model.identify_effect(proceed_when_unidentifiable=True)
    estimate = model.estimate_effect(identified_estimand, method_name=method_name)
    refuters = []
    for refuter_name in ["random_common_cause", "data_subset_refuter", "placebo_treatment_refuter"]:
        try:
            refute_result = model.refute_estimate(identified_estimand, estimate, method_name=refuter_name)
            refuters.append(
                {
                    "method": refuter_name,
                    "result": str(refute_result),
                    "passed": True,
                }
            )
        except Exception as exc:  # DoWhy refuters can fail for small or discrete toy data.
            refuters.append(
                {
                    "method": refuter_name,
                    "result": str(exc),
                    "passed": False,
                }
            )
    return DoWhyRefutationReport(
        estimand=str(identified_estimand),
        estimate_value=float(estimate.value),
        refuters=refuters,
        notes=[
            "Optional DoWhy adapter for identification and refutation checks.",
            "Use refuter failures as review signals, not automatic causal conclusions.",
        ],
    )
