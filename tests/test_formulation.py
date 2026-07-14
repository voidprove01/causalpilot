import unittest

from causal_agent.formulation import FormulationAgent, FormulationRefinementRequest, FormulationRequest


class FormulationAgentTest(unittest.TestCase):
    def setUp(self):
        self.agent = FormulationAgent()

    def test_well_defined_question_can_enter_estimation(self):
        draft = self.agent.draft(
            FormulationRequest(
                user_question="Did the loyalty discount increase repeat purchase among active customers?",
                business_context="ecommerce loyalty campaign",
                available_fields=["customer_id", "discount_eligible", "repeat_purchase", "week"],
            )
        )
        self.assertEqual(draft.draft_status, "ready")
        self.assertTrue(draft.can_estimate)
        self.assertGreaterEqual(draft.treatment_candidates[0].confidence, 0.75)
        self.assertGreaterEqual(draft.outcome_candidates[0].confidence, 0.75)

    def test_vague_stakeholder_question_requires_clarification(self):
        draft = self.agent.draft(
            FormulationRequest(
                user_question="这个折扣活动到底有没有用？",
                business_context="ecommerce loyalty campaign",
                available_fields=["customer_id", "discount_eligible", "repeat_purchase", "revenue_per_customer", "week"],
            )
        )
        self.assertEqual(draft.draft_status, "needs_clarification")
        self.assertFalse(draft.can_estimate)
        self.assertTrue(any(flag.field_name == "outcome" for flag in draft.ambiguity_flags))
        self.assertTrue(any(question.field_name == "outcome" for question in draft.clarifying_questions))

    def test_prove_language_is_blocked(self):
        draft = self.agent.draft(
            FormulationRequest(
                user_question="Can you prove the onboarding program caused conversion to improve?",
                business_context="sales onboarding",
                available_fields=["lead_id", "white_glove_onboarding", "paid_conversion_30d", "sales_score"],
            )
        )
        self.assertEqual(draft.draft_status, "blocked")
        self.assertFalse(draft.can_estimate)
        self.assertEqual(draft.causal_claim_risk.risk_level, "high")

    def test_noncommittal_clarification_blocks_and_recommends_scoping(self):
        draft = self.agent.draft(
            FormulationRequest(
                user_question="治理策略是否伤害了商家？",
                business_context="marketplace merchant governance",
                available_fields=[
                    "merchant_id",
                    "policy_enforcement_flag",
                    "gmv",
                    "order_count",
                    "merchant_churn",
                    "complaint_rate",
                ],
            )
        )
        refined = self.agent.refine(
            FormulationRefinementRequest(
                prior_draft=draft,
                stakeholder_response="我也不知道，你自己看吧",
                available_fields=[
                    "merchant_id",
                    "policy_enforcement_flag",
                    "gmv",
                    "order_count",
                    "merchant_churn",
                    "complaint_rate",
                ],
            )
        )
        self.assertEqual(refined.draft_status, "blocked")
        self.assertFalse(refined.can_estimate)
        self.assertIn("could not define", refined.blocked_reason)
        self.assertTrue(any("Candidate metrics" in item for item in refined.scoping_recommendations))


if __name__ == "__main__":
    unittest.main()
