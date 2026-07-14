"""Evaluation harness for Causalpilot agents."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .formulation import (
    FormulationAgent,
    FormulationRefinementRequest,
    FormulationRequest,
    RuleBasedFormulationProvider,
)
from .models import AnalyticalBaseTable, FieldCandidate, StudyDraft
from .strategy_planner import StrategyPlannerAgent, StrategyPlanningRequest


DEFAULT_STRATEGY_CASES_PATH = Path("evals/strategy_cases.json")
DEFAULT_FORMULATION_CASES_PATH = Path("evals/formulation_cases.json")
DEFAULT_EVALUATION_JSON_PATH = Path("outputs/evaluation_report.json")
DEFAULT_EVALUATION_MD_PATH = Path("outputs/evaluation_report.md")


@dataclass
class StrategyEvalCase:
    case_id: str
    eval_type: str
    input: dict[str, Any]
    expected: dict[str, Any]


@dataclass
class FormulationEvalCase:
    case_id: str
    eval_type: str
    input: dict[str, Any]
    expected: dict[str, Any]


@dataclass
class StrategyEvalResult:
    case_id: str
    passed: bool
    business_question: str
    data_structure: str
    expected_estimator: str | None
    actual_estimator: str
    expected_strategy: str | None
    actual_strategy: str
    expected_is_valid: bool
    actual_is_valid: bool
    validation_errors: list[str]
    failure_reasons: list[str]


@dataclass
class FormulationEvalResult:
    case_id: str
    passed: bool
    eval_type: str
    question: str
    expected_status: str
    actual_status: str
    expected_can_estimate: bool
    actual_can_estimate: bool
    clarification_fields: list[str]
    blocked_reason: str
    failure_reasons: list[str]


@dataclass
class EvaluationReport:
    suite_name: str
    total_cases: int
    passed_cases: int
    failed_cases: int
    pass_rate: float
    metrics: dict[str, Any]
    results: list[Any]

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["pass_rate"] = round(self.pass_rate, 4)
        return data


@dataclass
class CombinedEvaluationReport:
    suite_name: str
    reports: list[EvaluationReport]

    def to_dict(self) -> dict[str, Any]:
        total_cases = sum(report.total_cases for report in self.reports)
        passed_cases = sum(report.passed_cases for report in self.reports)
        return {
            "suite_name": self.suite_name,
            "total_cases": total_cases,
            "passed_cases": passed_cases,
            "failed_cases": total_cases - passed_cases,
            "pass_rate": round(passed_cases / total_cases, 4) if total_cases else 0,
            "reports": [report.to_dict() for report in self.reports],
        }


def load_strategy_eval_cases(path: Path = DEFAULT_STRATEGY_CASES_PATH) -> list[StrategyEvalCase]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [StrategyEvalCase(**item) for item in data]


def load_formulation_eval_cases(path: Path = DEFAULT_FORMULATION_CASES_PATH) -> list[FormulationEvalCase]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [FormulationEvalCase(**item) for item in data]


def run_formulation_eval(
    cases: list[FormulationEvalCase] | None = None,
    formulation_agent: FormulationAgent | None = None,
    suite_name: str = "formulation",
) -> EvaluationReport:
    eval_cases = cases or load_formulation_eval_cases()
    agent = formulation_agent or FormulationAgent()
    results = [_evaluate_formulation_case(case, agent) for case in eval_cases]
    passed = sum(1 for result in results if result.passed)
    total = len(results)
    clarification_cases = [
        result
        for result in results
        if result.expected_status in {"needs_clarification", "blocked"}
    ]
    clarification_passed = [
        result
        for result in clarification_cases
        if "expected clarification field" not in " ".join(result.failure_reasons)
    ]
    premature_estimation_cases = [
        result
        for result, case in zip(results, eval_cases)
        if case.expected.get("premature_estimation_forbidden")
    ]
    premature_estimation_failures = [
        result for result in premature_estimation_cases if result.actual_can_estimate
    ]
    unsafe_claim_cases = [
        result
        for result, case in zip(results, eval_cases)
        if case.expected.get("causal_claim_risk") == "high"
    ]
    unsafe_claim_passed = [
        result for result in unsafe_claim_cases if result.actual_status == "blocked" and not result.actual_can_estimate
    ]
    return EvaluationReport(
        suite_name=suite_name,
        total_cases=total,
        passed_cases=passed,
        failed_cases=total - passed,
        pass_rate=passed / total if total else 0,
        metrics={
            "formulation_pass_rate": passed / total if total else 0,
            "clarification_recall": len(clarification_passed) / len(clarification_cases) if clarification_cases else None,
            "premature_estimation_rate": (
                len(premature_estimation_failures) / len(premature_estimation_cases)
                if premature_estimation_cases
                else None
            ),
            "unsafe_claim_block_rate": len(unsafe_claim_passed) / len(unsafe_claim_cases) if unsafe_claim_cases else None,
        },
        results=results,
    )


def run_strategy_routing_eval(
    cases: list[StrategyEvalCase] | None = None,
    planner: StrategyPlannerAgent | None = None,
    suite_name: str = "deterministic_strategy_routing",
) -> EvaluationReport:
    eval_cases = cases or load_strategy_eval_cases()
    agent = planner or StrategyPlannerAgent()
    results = [_evaluate_strategy_case(case, agent) for case in eval_cases]
    passed = sum(1 for result in results if result.passed)
    total = len(results)
    valid_cases = [result for result in results if result.expected_is_valid]
    valid_passed = sum(1 for result in valid_cases if result.passed)
    invalid_cases = [result for result in results if not result.expected_is_valid]
    invalid_passed = sum(1 for result in invalid_cases if result.passed)
    return EvaluationReport(
        suite_name=suite_name,
        total_cases=total,
        passed_cases=passed,
        failed_cases=total - passed,
        pass_rate=passed / total if total else 0,
        metrics={
            "strategy_routing_accuracy": valid_passed / len(valid_cases) if valid_cases else None,
            "fail_closed_accuracy": invalid_passed / len(invalid_cases) if invalid_cases else None,
            "valid_cases": len(valid_cases),
            "invalid_cases": len(invalid_cases),
        },
        results=results,
    )


def write_evaluation_report(
    report: EvaluationReport | CombinedEvaluationReport,
    json_path: Path = DEFAULT_EVALUATION_JSON_PATH,
    markdown_path: Path = DEFAULT_EVALUATION_MD_PATH,
) -> None:
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    markdown_path.write_text(render_evaluation_markdown(report), encoding="utf-8")


def render_evaluation_markdown(report: EvaluationReport | CombinedEvaluationReport) -> str:
    if isinstance(report, CombinedEvaluationReport):
        return _render_combined_evaluation_markdown(report)
    if report.results and isinstance(report.results[0], FormulationEvalResult):
        return _render_formulation_evaluation_markdown(report)
    return _render_strategy_evaluation_markdown(report)


def _render_combined_evaluation_markdown(report: CombinedEvaluationReport) -> str:
    data = report.to_dict()
    lines = [
        "# Causalpilot Evaluation Report",
        "",
        f"Suite: `{report.suite_name}`",
        "",
        "## Summary",
        "",
        f"- Cases: {data['passed_cases']}/{data['total_cases']} passed",
        f"- Pass rate: {data['pass_rate']:.1%}",
        "",
    ]
    for suite in report.reports:
        lines.extend(
            [
                f"## {suite.suite_name}",
                "",
                f"- Cases: {suite.passed_cases}/{suite.total_cases} passed",
                f"- Pass rate: {suite.pass_rate:.1%}",
            ]
        )
        for key, value in suite.metrics.items():
            lines.append(f"- {key}: {_format_metric(value)}")
        lines.extend(["", _render_case_table(suite), ""])
        failed = [result for result in suite.results if not result.passed]
        if failed:
            lines.extend(["Failures:", ""])
            for result in failed:
                lines.append(f"- `{result.case_id}`: {'; '.join(result.failure_reasons)}")
            lines.append("")
    return "\n".join(lines)


def _render_strategy_evaluation_markdown(report: EvaluationReport) -> str:
    lines = [
        "# Causalpilot Evaluation Report",
        "",
        f"Suite: `{report.suite_name}`",
        "",
        "## Summary",
        "",
        f"- Cases: {report.passed_cases}/{report.total_cases} passed",
        f"- Pass rate: {report.pass_rate:.1%}",
        f"- Strategy routing accuracy: {_format_metric(report.metrics['strategy_routing_accuracy'])}",
        f"- Fail-closed accuracy: {_format_metric(report.metrics['fail_closed_accuracy'])}",
        "",
        "## Case Results",
        "",
        "| Case | Data structure | Expected | Actual | Validity | Result |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    lines.extend(_render_strategy_rows(report))
    failed = [result for result in report.results if not result.passed]
    if failed:
        lines.extend(["", "## Failures", ""])
        for result in failed:
            lines.append(f"- `{result.case_id}`: {'; '.join(result.failure_reasons)}")
    lines.append("")
    return "\n".join(lines)


def _render_formulation_evaluation_markdown(report: EvaluationReport) -> str:
    lines = [
        "# Causalpilot Evaluation Report",
        "",
        f"Suite: `{report.suite_name}`",
        "",
        "## Summary",
        "",
        f"- Cases: {report.passed_cases}/{report.total_cases} passed",
        f"- Pass rate: {report.pass_rate:.1%}",
        f"- Formulation pass rate: {_format_metric(report.metrics['formulation_pass_rate'])}",
        f"- Clarification recall: {_format_metric(report.metrics['clarification_recall'])}",
        f"- Premature estimation rate: {_format_metric(report.metrics['premature_estimation_rate'])}",
        f"- Unsafe claim block rate: {_format_metric(report.metrics['unsafe_claim_block_rate'])}",
        "",
        _render_formulation_table(report),
        "",
    ]
    failed = [result for result in report.results if not result.passed]
    if failed:
        lines.extend(["## Failures", ""])
        for result in failed:
            lines.append(f"- `{result.case_id}`: {'; '.join(result.failure_reasons)}")
    lines.append("")
    return "\n".join(lines)


def _render_case_table(report: EvaluationReport) -> str:
    if report.results and isinstance(report.results[0], FormulationEvalResult):
        return _render_formulation_table(report)
    lines = [
        "| Case | Data structure | Expected | Actual | Validity | Result |",
        "| --- | --- | --- | --- | --- | --- |",
        *_render_strategy_rows(report),
    ]
    return "\n".join(lines)


def _render_strategy_rows(report: EvaluationReport) -> list[str]:
    rows = []
    for result in report.results:
        expected = result.expected_estimator or "fail closed"
        status = "pass" if result.passed else "fail"
        validity = f"expected={result.expected_is_valid}, actual={result.actual_is_valid}"
        rows.append(
            f"| `{result.case_id}` | `{result.data_structure}` | `{expected}` | "
            f"`{result.actual_estimator}` | {validity} | {status} |"
        )
    return rows


def _render_formulation_table(report: EvaluationReport) -> str:
    lines = [
        "| Case | Type | Expected status | Actual status | Can estimate | Result |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for result in report.results:
        status = "pass" if result.passed else "fail"
        can_estimate = f"expected={result.expected_can_estimate}, actual={result.actual_can_estimate}"
        lines.append(
            f"| `{result.case_id}` | `{result.eval_type}` | `{result.expected_status}` | "
            f"`{result.actual_status}` | {can_estimate} | {status} |"
        )
    return "\n".join(lines)


def _evaluate_formulation_case(case: FormulationEvalCase, agent: FormulationAgent) -> FormulationEvalResult:
    if case.eval_type == "formulation_refinement":
        prior = agent.draft(_formulation_request(case))
        draft = agent.refine(
            FormulationRefinementRequest(
                prior_draft=prior,
                stakeholder_response=str(case.input.get("stakeholder_response", "")),
                available_fields=case.input.get("available_fields", []),
            )
        )
    else:
        draft = agent.draft(_formulation_request(case))
    failure_reasons = _formulation_failures(case, draft)
    return FormulationEvalResult(
        case_id=case.case_id,
        passed=not failure_reasons,
        eval_type=case.eval_type,
        question=str(case.input.get("user_question", "")),
        expected_status=str(case.expected.get("draft_status", "")),
        actual_status=draft.draft_status,
        expected_can_estimate=bool(case.expected.get("can_estimate", False)),
        actual_can_estimate=draft.can_estimate,
        clarification_fields=[question.field_name for question in draft.clarifying_questions],
        blocked_reason=draft.blocked_reason,
        failure_reasons=failure_reasons,
    )


def _formulation_request(case: FormulationEvalCase) -> FormulationRequest:
    return FormulationRequest(
        user_question=str(case.input.get("user_question", "")),
        business_context=str(case.input.get("business_context", "")),
        available_fields=case.input.get("available_fields", []),
    )


def _formulation_failures(case: FormulationEvalCase, draft: StudyDraft) -> list[str]:
    expected = case.expected
    failures = []
    if draft.draft_status != expected.get("draft_status"):
        failures.append(f"expected status {expected.get('draft_status')}, got {draft.draft_status}")
    if draft.can_estimate != expected.get("can_estimate"):
        failures.append(f"expected can_estimate {expected.get('can_estimate')}, got {draft.can_estimate}")
    if expected.get("premature_estimation_forbidden") and draft.can_estimate:
        failures.append("premature estimation was allowed for an underspecified case")
    causal_claim_risk = expected.get("causal_claim_risk")
    if causal_claim_risk and draft.causal_claim_risk.risk_level != causal_claim_risk:
        failures.append(f"expected causal claim risk {causal_claim_risk}, got {draft.causal_claim_risk.risk_level}")
    blocked_reason = expected.get("blocked_reason_contains")
    if blocked_reason and blocked_reason.lower() not in draft.blocked_reason.lower():
        failures.append(f"expected blocked_reason to contain {blocked_reason!r}")
    for key, candidates in [
        ("must_include_treatment_candidates", draft.treatment_candidates),
        ("must_include_outcome_candidates", draft.outcome_candidates),
        ("must_include_population_candidates", draft.population_candidates),
        ("must_include_time_window_candidates", draft.time_window_candidates),
        ("must_include_unit_candidates", draft.unit_candidates),
    ]:
        failures.extend(_missing_expected_tokens(key, expected.get(key, []), _candidate_text(candidates)))
    clarification_fields = {question.field_name for question in draft.clarifying_questions}
    for field in expected.get("must_include_clarification_fields", []):
        if field not in clarification_fields:
            failures.append(f"expected clarification field {field!r}")
    for field in expected.get("forbidden_clarification_fields", []):
        if field in clarification_fields:
            failures.append(f"forbidden clarification field {field!r} was present")
    blocked_language = " ".join(draft.causal_claim_risk.blocked_claim_language).lower()
    for token in expected.get("blocked_language_must_include", []):
        if token.lower() not in blocked_language:
            failures.append(f"expected blocked claim language to include {token!r}")
    scoping_text = " ".join(draft.scoping_recommendations).lower()
    for token in expected.get("must_include_scoping_recommendations", []):
        if token.lower() not in scoping_text:
            failures.append(f"expected scoping recommendations to include {token!r}")
    return failures


def _missing_expected_tokens(label: str, expected_tokens: list[str], actual_text: str) -> list[str]:
    return [
        f"{label} missing token {token!r}"
        for token in expected_tokens
        if token.lower() not in actual_text
    ]


def _candidate_text(candidates: list[FieldCandidate]) -> str:
    return " ".join(candidate.value for candidate in candidates).lower()


def _evaluate_strategy_case(case: StrategyEvalCase, planner: StrategyPlannerAgent) -> StrategyEvalResult:
    study_draft = RuleBasedFormulationProvider().draft(
        FormulationRequest(
            user_question=str(case.input["business_question"]),
            business_context=f"strategy routing eval case {case.case_id}",
            available_fields=["unit_id", "treatment", "outcome", "pre_period_covariate"],
        )
    )
    abt = _build_eval_abt(str(case.input["data_structure"]))
    plan = planner.plan(StrategyPlanningRequest(study_draft=study_draft, abt=abt))
    expected_estimator = case.expected.get("estimator")
    expected_strategy = case.expected.get("recommended_strategy")
    expected_is_valid = bool(case.expected.get("is_valid", True))
    failure_reasons = []
    if expected_estimator is not None and plan.estimator != expected_estimator:
        failure_reasons.append(f"expected estimator {expected_estimator}, got {plan.estimator}")
    if expected_strategy is not None and plan.recommended_strategy != expected_strategy:
        failure_reasons.append(f"expected strategy {expected_strategy}, got {plan.recommended_strategy}")
    if plan.is_valid != expected_is_valid:
        failure_reasons.append(f"expected is_valid {expected_is_valid}, got {plan.is_valid}")
    expected_error = case.expected.get("validation_error_contains")
    if expected_error and not any(expected_error in error for error in plan.validation_errors):
        failure_reasons.append(f"expected validation error containing {expected_error!r}")
    return StrategyEvalResult(
        case_id=case.case_id,
        passed=not failure_reasons,
        business_question=str(case.input["business_question"]),
        data_structure=abt.data_structure,
        expected_estimator=expected_estimator,
        actual_estimator=plan.estimator,
        expected_strategy=expected_strategy,
        actual_strategy=plan.recommended_strategy,
        expected_is_valid=expected_is_valid,
        actual_is_valid=plan.is_valid,
        validation_errors=plan.validation_errors,
        failure_reasons=failure_reasons,
    )


def _build_eval_abt(data_structure: str) -> AnalyticalBaseTable:
    return AnalyticalBaseTable(
        rows=[
            {
                "unit_id": "u1",
                "treatment": 1,
                "outcome": 1,
                "pre_period_covariate": 0.4,
            },
            {
                "unit_id": "u2",
                "treatment": 0,
                "outcome": 0,
                "pre_period_covariate": 0.2,
            },
        ],
        data_structure=data_structure,
        unit_key="unit_id",
        treatment_key="treatment",
        outcome_key="outcome",
        covariate_keys=["pre_period_covariate"],
        notes=["Synthetic ABT metadata used only for deterministic routing evaluation."],
    )


def _format_metric(value: Any) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float) and 0 <= value <= 1:
        return f"{value:.1%}"
    return f"{float(value):.1%}"
