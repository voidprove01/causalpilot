import unittest

from causal_agent.post_estimation import PostEstimationDeepDiveAgent
from causal_agent.workflow import run_demo_study


class PostEstimationTest(unittest.TestCase):
    def test_experiment_null_result_triggers_power_and_followups(self):
        result = run_demo_study(data_structure="experiment")
        report = PostEstimationDeepDiveAgent().investigate(result)
        actions = {action.action for action in report.recommended_actions}
        self.assertTrue(report.triggered)
        self.assertIn("power_mde_check", actions)
        self.assertIn("exposure_compliance_check", actions)
        self.assertIn("outcome_window_sensitivity", actions)
        power = next(action for action in report.recommended_actions if action.action == "power_mde_check")
        self.assertIn("mde_80_power", power.details)
        self.assertGreater(power.details["mde_80_power"], 0)

    def test_study_result_includes_post_estimation_artifact(self):
        result = run_demo_study(data_structure="experiment")
        data = result.to_dict()
        self.assertIn("post_estimation", data)
        self.assertTrue(data["post_estimation"]["recommended_actions"])
        self.assertIn("Post-estimation follow-up", result.stakeholder_report)


if __name__ == "__main__":
    unittest.main()
