"""Strategy planner agents with strict local validation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from .formulation import FormulationRequest, RuleBasedFormulationProvider
from .models import AnalyticalBaseTable, StrategyPlan, StudyDraft, WarehouseProfile
from .openai_client import OpenAIResponsesJSONClient


AVAILABLE_ESTIMATORS = {
    "difference_in_differences",
    "difference_in_means",
    "regression_adjusted_experiment",
    "nearest_neighbor_matching",
    "regression_adjusted_observational",
    "synthetic_control",
    "bsts_causal_impact",
}


@dataclass
class StrategyPlanningRequest:
    study_draft: StudyDraft
    abt: AnalyticalBaseTable
    warehouse_profile: WarehouseProfile | None = None


class StrategyPlannerProvider(Protocol):
    def plan(self, request: StrategyPlanningRequest) -> StrategyPlan:
        """Return a structured candidate causal strategy plan."""


class RuleBasedStrategyPlannerProvider:
    def plan(self, request: StrategyPlanningRequest) -> StrategyPlan:
        mapping = {
            "panel": ("Difference-in-differences", "difference_in_differences"),
            "experiment": ("Randomized experiment", "difference_in_means"),
            "experiment_adjusted": ("Regression-adjusted experiment", "regression_adjusted_experiment"),
            "cross_sectional": ("Nearest-neighbor matching", "nearest_neighbor_matching"),
            "cross_sectional_adjusted": ("Regression-adjusted observational", "regression_adjusted_observational"),
            "aggregate_panel": ("Synthetic control", "synthetic_control"),
            "time_series": ("Bayesian structural time series", "bsts_causal_impact"),
        }
        if request.abt.data_structure not in mapping:
            return StrategyPlan(
                data_structure=request.abt.data_structure,
                recommended_strategy="No valid strategy",
                estimator="unsupported",
                reasoning_summary=f"No implemented strategy supports ABT data structure {request.abt.data_structure}.",
                required_assumptions=["data structure must map to a supported causal design"],
                required_diagnostics=["manual review required"],
                fallback_strategy="clarify data grain and assignment mechanism before estimation",
                claim_language_limit="do not make causal claims",
                plan_confidence=0,
            )
        strategy, estimator = mapping[request.abt.data_structure]
        return StrategyPlan(
            data_structure=request.abt.data_structure,
            recommended_strategy=strategy,
            estimator=estimator,
            reasoning_summary=f"Selected {strategy} from ABT data structure {request.abt.data_structure}.",
            required_assumptions=_assumptions_for(estimator),
            required_diagnostics=_diagnostics_for(estimator),
            fallback_strategy="directional association only",
            claim_language_limit="causal only if diagnostics and reliability gates pass",
            plan_confidence=0.82,
        )


class OpenAIStrategyPlannerProvider:
    def __init__(self, client: OpenAIResponsesJSONClient | None = None) -> None:
        self.client = client or OpenAIResponsesJSONClient()

    def plan(self, request: StrategyPlanningRequest) -> StrategyPlan:
        payload = {
            "study_draft": request.study_draft.to_dict(),
            "abt_profile": {
                "data_structure": request.abt.data_structure,
                "unit_key": request.abt.unit_key,
                "treatment_key": request.abt.treatment_key,
                "outcome_key": request.abt.outcome_key,
                "covariate_keys": request.abt.covariate_keys,
                "row_count": len(request.abt.rows),
            },
            "warehouse_profile": request.warehouse_profile.to_dict() if request.warehouse_profile else None,
            "available_estimators": sorted(AVAILABLE_ESTIMATORS),
        }
        data = self.client.create_json(
            system_prompt=(
                "You are the strategy planner for a causal analytics workflow. "
                "Recommend an identification strategy and implemented estimator from the allowed list. "
                "Do not estimate effects. Do not make causal conclusions. "
                "Include assumptions, diagnostics, fallback, and claim-language limits."
            ),
            user_payload=payload,
            schema_name="strategy_plan",
            schema=strategy_plan_json_schema(),
        )
        return strategy_plan_from_dict(data)


class StrategyPlannerAgent:
    def __init__(self, provider: StrategyPlannerProvider | None = None) -> None:
        self.provider = provider or RuleBasedStrategyPlannerProvider()

    def plan(self, request: StrategyPlanningRequest) -> StrategyPlan:
        plan = self.provider.plan(request)
        return validate_strategy_plan(plan, request.abt)


def validate_strategy_plan(plan: StrategyPlan, abt: AnalyticalBaseTable) -> StrategyPlan:
    errors = []
    if plan.estimator not in AVAILABLE_ESTIMATORS:
        errors.append(f"Estimator is not implemented: {plan.estimator}.")
    expected_by_structure = {
        "panel": {"difference_in_differences"},
        "experiment": {"difference_in_means"},
        "experiment_adjusted": {"regression_adjusted_experiment"},
        "cross_sectional": {"nearest_neighbor_matching"},
        "cross_sectional_adjusted": {"regression_adjusted_observational"},
        "aggregate_panel": {"synthetic_control"},
        "time_series": {"bsts_causal_impact"},
    }
    expected = expected_by_structure.get(abt.data_structure, set())
    if abt.data_structure not in expected_by_structure:
        errors.append(f"Unsupported data structure: {abt.data_structure}.")
    if expected and plan.estimator not in expected:
        errors.append(f"Estimator {plan.estimator} is not valid for data structure {abt.data_structure}.")
    if plan.plan_confidence < 0.70:
        errors.append("Planner confidence is below 0.70.")
    if len(plan.required_assumptions) < 3:
        errors.append("Plan must include at least three assumptions.")
    if len(plan.required_diagnostics) < 2:
        errors.append("Plan must include at least two diagnostics.")
    plan.validation_errors = errors
    plan.is_valid = not errors
    return plan


def strategy_plan_from_dict(data: dict[str, Any]) -> StrategyPlan:
    return StrategyPlan(
        data_structure=str(data.get("data_structure", "")),
        recommended_strategy=str(data.get("recommended_strategy", "")),
        estimator=str(data.get("estimator", "")),
        reasoning_summary=str(data.get("reasoning_summary", "")),
        required_assumptions=[str(item) for item in data.get("required_assumptions", [])],
        required_diagnostics=[str(item) for item in data.get("required_diagnostics", [])],
        fallback_strategy=str(data.get("fallback_strategy", "directional association only")),
        claim_language_limit=str(data.get("claim_language_limit", "causal only if reliability gates pass")),
        plan_confidence=float(data.get("plan_confidence", 0)),
    )


def strategy_plan_json_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "data_structure": {"type": "string"},
            "recommended_strategy": {"type": "string"},
            "estimator": {"type": "string"},
            "reasoning_summary": {"type": "string"},
            "required_assumptions": {"type": "array", "items": {"type": "string"}},
            "required_diagnostics": {"type": "array", "items": {"type": "string"}},
            "fallback_strategy": {"type": "string"},
            "claim_language_limit": {"type": "string"},
            "plan_confidence": {"type": "number", "minimum": 0, "maximum": 1},
        },
        "required": [
            "data_structure",
            "recommended_strategy",
            "estimator",
            "reasoning_summary",
            "required_assumptions",
            "required_diagnostics",
            "fallback_strategy",
            "claim_language_limit",
            "plan_confidence",
        ],
    }


def demo_strategy_plan(abt: AnalyticalBaseTable) -> StrategyPlan:
    draft = RuleBasedFormulationProvider().draft(
        FormulationRequest(
            user_question="Did this intervention work?",
            business_context="demo strategy planning",
            available_fields=[abt.unit_key, abt.treatment_key, abt.outcome_key, *abt.covariate_keys],
        )
    )
    return StrategyPlannerAgent().plan(StrategyPlanningRequest(study_draft=draft, abt=abt))


def _assumptions_for(estimator: str) -> list[str]:
    return {
        "difference_in_differences": ["parallel trends", "no anticipation", "no spillovers"],
        "difference_in_means": ["random assignment", "no interference", "consistent outcome window"],
        "regression_adjusted_experiment": ["random assignment", "pre-treatment covariates", "adequate outcome model"],
        "nearest_neighbor_matching": ["observed confounding only", "overlap", "pre-treatment covariates"],
        "regression_adjusted_observational": ["observed confounding only", "adequate functional form", "overlap"],
        "synthetic_control": ["good pre-period fit", "clean donor pool", "no spillovers"],
        "bsts_causal_impact": ["stable pre-period relationship", "unaffected controls", "no concurrent shocks"],
    }.get(estimator, ["assumptions must be specified"])


def _diagnostics_for(estimator: str) -> list[str]:
    return {
        "difference_in_differences": ["pretrend check", "placebo test"],
        "difference_in_means": ["sample ratio check", "arm balance"],
        "regression_adjusted_experiment": ["arm balance", "covariate adjustment sensitivity"],
        "nearest_neighbor_matching": ["covariate balance", "overlap"],
        "regression_adjusted_observational": ["covariate balance", "overlap", "model sensitivity"],
        "synthetic_control": ["pre-period RMSE", "placebo-in-space"],
        "bsts_causal_impact": ["pre-period residual fit", "control covariate stability"],
    }.get(estimator, ["diagnostics must be specified"])
