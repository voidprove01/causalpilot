import unittest

from causal_agent.formulation import FormulationRequest, OpenAIFormulationProvider
from causal_agent.openai_client import OpenAIResponsesJSONClient
from causal_agent.strategy_planner import (
    OpenAIStrategyPlannerProvider,
    StrategyPlannerAgent,
    StrategyPlanningRequest,
)
from causal_agent.workflow import build_experiment_abt, generate_experiment_data


def fake_client(payload):
    return OpenAIResponsesJSONClient(
        api_key="test-key",
        model="test-model",
        transport=lambda url, headers, body, timeout: {"output_text": __import__("json").dumps(payload)},
    )


class OpenAIProviderTest(unittest.TestCase):
    def test_openai_formulation_provider_recomputes_local_gate(self):
        provider = OpenAIFormulationProvider(
            client=fake_client(
                {
                    "raw_question": "Did onboarding improve activation among new signups?",
                    "draft_status": "ready",
                    "treatment_candidates": [
                        {
                            "field_name": "treatment",
                            "value": "email_variant_b",
                            "confidence": 0.9,
                            "evidence": "Variant field is available.",
                            "source": "available_fields",
                        }
                    ],
                    "outcome_candidates": [
                        {
                            "field_name": "outcome",
                            "value": "activated_14d",
                            "confidence": 0.88,
                            "evidence": "Activation field is available.",
                            "source": "available_fields",
                        }
                    ],
                    "population_candidates": [
                        {
                            "field_name": "population",
                            "value": "new signups",
                            "confidence": 0.8,
                            "evidence": "Question mentions signups.",
                            "source": "user_question",
                        }
                    ],
                    "time_window_candidates": [],
                    "unit_candidates": [
                        {
                            "field_name": "unit",
                            "value": "account",
                            "confidence": 0.86,
                            "evidence": "account_id exists.",
                            "source": "available_fields",
                        }
                    ],
                    "decision_candidates": [],
                    "ambiguity_flags": [],
                    "clarifying_questions": [],
                    "causal_claim_risk": {"risk_level": "low", "reasons": [], "blocked_claim_language": []},
                    "recommended_next_action": "Proceed.",
                    "can_estimate": True,
                }
            )
        )
        draft = provider.draft(
            FormulationRequest(
                "Did onboarding improve activation among new signups?",
                available_fields=["account_id", "email_variant_b", "activated_14d"],
            )
        )
        self.assertTrue(draft.can_estimate)
        self.assertEqual(draft.draft_status, "ready")

    def test_openai_strategy_plan_is_validated_locally(self):
        rows = generate_experiment_data()
        abt = build_experiment_abt(rows)
        formulation = OpenAIFormulationProvider(
            client=fake_client(
                {
                    "raw_question": "Did variant B improve activation?",
                    "draft_status": "ready",
                    "treatment_candidates": [
                        {"field_name": "treatment", "value": "email_variant_b", "confidence": 0.9, "evidence": "", "source": "available_fields"}
                    ],
                    "outcome_candidates": [
                        {"field_name": "outcome", "value": "activated_14d", "confidence": 0.9, "evidence": "", "source": "available_fields"}
                    ],
                    "population_candidates": [
                        {"field_name": "population", "value": "new signups", "confidence": 0.8, "evidence": "", "source": "user_question"}
                    ],
                    "time_window_candidates": [],
                    "unit_candidates": [
                        {"field_name": "unit", "value": "account", "confidence": 0.9, "evidence": "", "source": "available_fields"}
                    ],
                    "decision_candidates": [],
                    "ambiguity_flags": [],
                    "clarifying_questions": [],
                    "causal_claim_risk": {"risk_level": "low", "reasons": [], "blocked_claim_language": []},
                    "recommended_next_action": "Proceed.",
                    "can_estimate": True,
                }
            )
        ).draft(FormulationRequest("Did variant B improve activation?"))
        provider = OpenAIStrategyPlannerProvider(
            client=fake_client(
                {
                    "data_structure": "experiment",
                    "recommended_strategy": "Synthetic control",
                    "estimator": "synthetic_control",
                    "reasoning_summary": "Bad plan for test.",
                    "required_assumptions": ["a", "b", "c"],
                    "required_diagnostics": ["x", "y"],
                    "fallback_strategy": "directional only",
                    "claim_language_limit": "causal only if valid",
                    "plan_confidence": 0.95,
                }
            )
        )
        plan = StrategyPlannerAgent(provider).plan(StrategyPlanningRequest(study_draft=formulation, abt=abt))
        self.assertFalse(plan.is_valid)
        self.assertTrue(any("not valid for data structure" in error for error in plan.validation_errors))


if __name__ == "__main__":
    unittest.main()
