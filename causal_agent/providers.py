"""Provider factories for LLM-first runtime configuration."""

from __future__ import annotations

import os

from .formulation import FormulationAgent, OpenAIFormulationProvider, RuleBasedFormulationProvider
from .openai_client import OpenAIClientError
from .strategy_planner import OpenAIStrategyPlannerProvider, RuleBasedStrategyPlannerProvider, StrategyPlannerAgent


OPENAI_PROVIDER = "openai"
RULE_BASED_PROVIDER = "rule_based"


def configured_provider_mode() -> str:
    return os.getenv("CAUSALPILOT_PROVIDER", OPENAI_PROVIDER).strip().lower()


def default_formulation_agent() -> FormulationAgent:
    mode = configured_provider_mode()
    if mode == RULE_BASED_PROVIDER:
        return FormulationAgent(provider=RuleBasedFormulationProvider())
    if mode != OPENAI_PROVIDER:
        raise ValueError(f"Unsupported CAUSALPILOT_PROVIDER: {mode}.")
    _require_openai_api_key()
    return FormulationAgent(provider=OpenAIFormulationProvider())


def default_strategy_planner_agent() -> StrategyPlannerAgent:
    mode = configured_provider_mode()
    if mode == RULE_BASED_PROVIDER:
        return StrategyPlannerAgent(provider=RuleBasedStrategyPlannerProvider())
    if mode != OPENAI_PROVIDER:
        raise ValueError(f"Unsupported CAUSALPILOT_PROVIDER: {mode}.")
    _require_openai_api_key()
    return StrategyPlannerAgent(provider=OpenAIStrategyPlannerProvider())


def _require_openai_api_key() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise OpenAIClientError(
            "OPENAI_API_KEY is not set. Export it before running the LLM-backed demo, "
            "or set CAUSALPILOT_PROVIDER=rule_based for offline tests."
        )
