import json
import tempfile
import unittest
from pathlib import Path

from causal_agent.evaluation import (
    CombinedEvaluationReport,
    load_formulation_eval_cases,
    load_strategy_eval_cases,
    run_formulation_eval,
    run_strategy_routing_eval,
    write_evaluation_report,
)


class EvaluationTest(unittest.TestCase):
    def test_formulation_eval_cases_load(self):
        cases = load_formulation_eval_cases()
        self.assertEqual(len(cases), 8)
        self.assertTrue(all(case.eval_type in {"formulation", "formulation_refinement"} for case in cases))
        expected_statuses = {case.expected["draft_status"] for case in cases}
        self.assertTrue({"ready", "needs_clarification", "blocked"}.issubset(expected_statuses))

    def test_strategy_routing_eval_cases_load(self):
        cases = load_strategy_eval_cases()
        self.assertEqual(len(cases), 8)
        self.assertTrue(all(case.eval_type == "strategy_routing" for case in cases))

    def test_strategy_routing_eval_passes_golden_cases(self):
        report = run_strategy_routing_eval()
        self.assertEqual(report.total_cases, 8)
        self.assertEqual(report.failed_cases, 0)
        self.assertEqual(report.metrics["strategy_routing_accuracy"], 1)
        self.assertEqual(report.metrics["fail_closed_accuracy"], 1)

    def test_formulation_eval_runs_and_reports_metrics(self):
        report = run_formulation_eval()
        self.assertEqual(report.total_cases, 8)
        self.assertIn("formulation_pass_rate", report.metrics)
        self.assertIn("premature_estimation_rate", report.metrics)
        self.assertIn("clarification_recall", report.metrics)

    def test_strategy_routing_eval_writes_reports(self):
        report = run_strategy_routing_eval()
        with tempfile.TemporaryDirectory() as tmp:
            json_path = Path(tmp) / "evaluation_report.json"
            md_path = Path(tmp) / "evaluation_report.md"
            write_evaluation_report(report, json_path=json_path, markdown_path=md_path)
            data = json.loads(json_path.read_text(encoding="utf-8"))
            markdown = md_path.read_text(encoding="utf-8")
        self.assertEqual(data["suite_name"], "deterministic_strategy_routing")
        self.assertIn("Strategy routing accuracy", markdown)

    def test_combined_eval_writes_reports(self):
        report = CombinedEvaluationReport(
            suite_name="test_agent_eval",
            reports=[run_formulation_eval(), run_strategy_routing_eval()],
        )
        with tempfile.TemporaryDirectory() as tmp:
            json_path = Path(tmp) / "evaluation_report.json"
            md_path = Path(tmp) / "evaluation_report.md"
            write_evaluation_report(report, json_path=json_path, markdown_path=md_path)
            data = json.loads(json_path.read_text(encoding="utf-8"))
            markdown = md_path.read_text(encoding="utf-8")
        self.assertEqual(data["suite_name"], "test_agent_eval")
        self.assertIn("formulation_pass_rate", markdown)
        self.assertIn("strategy_routing_accuracy", markdown)


if __name__ == "__main__":
    unittest.main()
