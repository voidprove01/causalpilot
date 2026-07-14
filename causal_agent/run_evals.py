"""CLI entry point for Causalpilot evaluation suites."""

from __future__ import annotations

from .evaluation import CombinedEvaluationReport, run_formulation_eval, run_strategy_routing_eval, write_evaluation_report
from .providers import configured_provider_mode, default_formulation_agent, default_strategy_planner_agent


def main() -> None:
    formulation_agent = default_formulation_agent()
    planner = default_strategy_planner_agent()
    mode = configured_provider_mode()
    formulation_report = run_formulation_eval(
        formulation_agent=formulation_agent,
        suite_name=f"{mode}_formulation",
    )
    strategy_report = run_strategy_routing_eval(
        planner=planner,
        suite_name=f"{mode}_strategy_routing",
    )
    report = CombinedEvaluationReport(
        suite_name=f"{mode}_agent_evaluation",
        reports=[formulation_report, strategy_report],
    )
    write_evaluation_report(report)
    print(
        "Formulation eval: "
        f"{formulation_report.passed_cases}/{formulation_report.total_cases} passed "
        f"({formulation_report.pass_rate:.1%})."
    )
    print(
        "Strategy routing eval: "
        f"{strategy_report.passed_cases}/{strategy_report.total_cases} passed "
        f"({strategy_report.pass_rate:.1%})."
    )
    print("Wrote outputs/evaluation_report.json and outputs/evaluation_report.md.")


if __name__ == "__main__":
    main()
