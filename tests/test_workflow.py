import unittest

from causal_agent.workflow import (
    build_abt,
    build_cross_sectional_abt,
    build_experiment_abt,
    build_regression_adjusted_cross_sectional_abt,
    build_regression_adjusted_experiment_abt,
    build_aggregate_panel_abt,
    build_time_series_abt,
    discover_data,
    generate_aggregate_panel_data,
    generate_cross_sectional_data,
    generate_demo_panel,
    generate_experiment_data,
    generate_time_series_data,
    run_demo_study,
)


class WorkflowTest(unittest.TestCase):
    def test_demo_data_has_expected_shape(self):
        rows = generate_demo_panel()
        discovery = discover_data(rows)
        self.assertEqual(len(rows), 2880)
        self.assertIn("discount_eligible", discovery.candidate_treatment_fields)
        self.assertIn("repeat_purchase", discovery.candidate_outcome_fields)

    def test_abt_preserves_unit_level_rows(self):
        rows = generate_demo_panel()
        abt = build_abt(rows)
        self.assertEqual(len(abt.rows), 240)
        self.assertEqual(abt.unit_key, "customer_id")
        self.assertEqual(abt.treatment_key, "treated_group")

    def test_demo_study_passes_causal_gates(self):
        result = run_demo_study()
        self.assertEqual(result.strategy.name, "Difference-in-differences")
        self.assertEqual(result.strategy.estimator, "difference_in_differences")
        self.assertTrue(all(gate.passed for gate in result.reliability_gates))
        self.assertIn("Causal conclusion", result.stakeholder_report)

    def test_experiment_study_uses_ab_test_estimator(self):
        rows = generate_experiment_data()
        discovery = discover_data(rows)
        abt = build_experiment_abt(rows)
        result = run_demo_study(data_structure="experiment")
        self.assertIn("email_variant_b", discovery.candidate_treatment_fields)
        self.assertEqual(abt.data_structure, "experiment")
        self.assertEqual(result.strategy.name, "Randomized experiment")
        self.assertEqual(result.strategy.estimator, "difference_in_means")
        self.assertTrue(all(gate.passed for gate in result.reliability_gates))

    def test_regression_adjusted_experiment_uses_adjusted_estimator(self):
        rows = generate_experiment_data()
        abt = build_regression_adjusted_experiment_abt(rows)
        result = run_demo_study(data_structure="experiment_adjusted")
        self.assertEqual(abt.data_structure, "experiment_adjusted")
        self.assertEqual(result.strategy.name, "Regression-adjusted experiment")
        self.assertEqual(result.strategy.estimator, "regression_adjusted_experiment")
        self.assertIn("adjustment_covariates", result.estimate.details)
        self.assertTrue(all(gate.passed for gate in result.reliability_gates))

    def test_cross_sectional_study_uses_matching_estimator(self):
        rows = generate_cross_sectional_data()
        discovery = discover_data(rows)
        abt = build_cross_sectional_abt(rows)
        result = run_demo_study(data_structure="cross_sectional")
        self.assertIn("white_glove_onboarding", discovery.candidate_treatment_fields)
        self.assertEqual(abt.data_structure, "cross_sectional")
        self.assertEqual(result.strategy.name, "Nearest-neighbor matching")
        self.assertEqual(result.strategy.estimator, "nearest_neighbor_matching")
        self.assertTrue(all(gate.passed for gate in result.reliability_gates))

    def test_regression_adjusted_observational_uses_adjusted_estimator(self):
        rows = generate_cross_sectional_data()
        abt = build_regression_adjusted_cross_sectional_abt(rows)
        result = run_demo_study(data_structure="cross_sectional_adjusted")
        self.assertEqual(abt.data_structure, "cross_sectional_adjusted")
        self.assertEqual(result.strategy.name, "Regression-adjusted observational")
        self.assertEqual(result.strategy.estimator, "regression_adjusted_observational")
        self.assertIn("adjustment_covariates", result.estimate.details)
        self.assertTrue(all(gate.passed for gate in result.reliability_gates))

    def test_aggregate_panel_study_uses_synthetic_control(self):
        rows = generate_aggregate_panel_data()
        abt = build_aggregate_panel_abt(rows)
        result = run_demo_study(data_structure="aggregate_panel")
        self.assertEqual(abt.data_structure, "aggregate_panel")
        self.assertEqual(result.strategy.name, "Synthetic control")
        self.assertEqual(result.strategy.estimator, "synthetic_control")
        self.assertEqual(result.estimate.treated_units, 1)
        self.assertGreaterEqual(result.estimate.control_units, 3)
        self.assertTrue(all(gate.passed for gate in result.reliability_gates))

    def test_time_series_study_uses_bsts_style_estimator(self):
        rows = generate_time_series_data()
        abt = build_time_series_abt(rows)
        result = run_demo_study(data_structure="time_series")
        self.assertEqual(abt.data_structure, "time_series")
        self.assertEqual(result.strategy.name, "Bayesian structural time series")
        self.assertEqual(result.strategy.estimator, "bsts_causal_impact")
        self.assertEqual(result.estimate.treated_units, 1)
        self.assertTrue(all(gate.passed for gate in result.reliability_gates))


if __name__ == "__main__":
    unittest.main()
