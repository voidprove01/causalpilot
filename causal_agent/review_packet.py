"""Human-readable causal study review packets."""

from __future__ import annotations

from .models import StudyResult


def render_review_packet(result: StudyResult) -> str:
    """Render a compact technical review packet for a causal study."""

    gates_passed = sum(1 for gate in result.reliability_gates if gate.passed)
    total_gates = len(result.reliability_gates)
    return "\n".join(
        [
            "# Causal Study Review Packet",
            "",
            "## Executive Summary",
            "",
            f"- Question: {result.question.raw_question}",
            f"- Claim strength: {result.claim_strength}",
            f"- Estimated effect: {_effect_summary(result)}",
            f"- Reliability gates: {gates_passed}/{total_gates} passed",
            f"- Main caveat: {_main_caveat(result)}",
            "",
            "## Causal Design",
            "",
            f"- Unit: {result.question.unit}",
            f"- Treatment: {result.question.treatment}",
            f"- Outcome: {result.question.outcome}",
            f"- Population: {result.question.population}",
            f"- Estimand: {result.question.estimand}",
            f"- Strategy: {result.strategy.name}",
            f"- Estimator: {result.strategy.estimator}",
            f"- Rationale: {result.strategy.rationale}",
            "",
            "## Data And ABT",
            "",
            f"- Data structure: {result.abt.data_structure}",
            f"- Source row count: {result.data_discovery.row_count}",
            f"- ABT row count: {len(result.abt.rows)}",
            f"- ABT unit key: `{result.abt.unit_key}`",
            f"- Treatment key: `{result.abt.treatment_key}`",
            f"- Outcome key: `{result.abt.outcome_key}`",
            f"- Candidate control keys: {_format_list(result.abt.covariate_keys)}",
            f"- Candidate time fields: {_format_list(result.data_discovery.candidate_time_fields)}",
            "",
            "## Assumptions",
            "",
            *_bullet_lines(result.strategy.assumptions),
            "",
            "## Diagnostics And Gates",
            "",
            "| Gate | Status | Evidence |",
            "| --- | --- | --- |",
            *[
                f"| {gate.label} | {'pass' if gate.passed else 'fail'} | {_escape_table(gate.evidence)} |"
                for gate in result.reliability_gates
            ],
            "",
            "## Diagnostic Metrics",
            "",
            f"- Max standardized mean difference: {result.diagnostics.max_standardized_mean_difference:.3f}",
            f"- Pretrend gap: {result.diagnostics.pretrend_gap:.3f}",
            f"- Placebo effect: {result.diagnostics.placebo_effect:.3f}",
            f"- Overlap score: {result.diagnostics.overlap_score:.3f}",
            f"- Passed diagnostics: {_format_passed(result.diagnostics.passed)}",
            "",
            "## Post-Estimation Follow-Up",
            "",
            *_post_estimation_lines(result),
            "",
            "## Reviewer Checklist",
            "",
            "- Is the treatment definition concrete and aligned with the decision?",
            "- Is the outcome metric and analysis window decision-relevant?",
            "- Does the ABT grain match the causal unit?",
            "- Are controls measured before treatment and free of leakage?",
            "- Is there interference, spillover, or contamination risk?",
            "- Are diagnostics strong enough for the reported claim strength?",
            "- Are post-estimation deep dives clearly labeled as exploratory?",
            "",
        ]
    )


def _effect_summary(result: StudyResult) -> str:
    outcome = result.question.outcome.lower()
    if any(token in outcome for token in ["rate", "conversion", "activation", "purchase"]):
        return (
            f"{result.estimate.effect * 100:.1f} pp "
            f"[{result.estimate.ci_low * 100:.1f}, {result.estimate.ci_high * 100:.1f}]"
        )
    return f"{result.estimate.effect:,.2f} [{result.estimate.ci_low:,.2f}, {result.estimate.ci_high:,.2f}]"


def _main_caveat(result: StudyResult) -> str:
    failed_gates = [gate.label for gate in result.reliability_gates if not gate.passed]
    if failed_gates:
        return f"Failed gates: {', '.join(failed_gates)}."
    if result.post_estimation and result.post_estimation.trigger_reasons:
        return result.post_estimation.trigger_reasons[0]
    return "No immediate gate failure; assumptions still require expert review."


def _format_list(items: list[str]) -> str:
    return ", ".join(f"`{item}`" for item in items) if items else "none"


def _bullet_lines(items: list[str]) -> list[str]:
    return [f"- {item}" for item in items] if items else ["- none documented"]


def _post_estimation_lines(result: StudyResult) -> list[str]:
    if not result.post_estimation or not result.post_estimation.recommended_actions:
        return ["- No follow-up actions triggered."]
    lines = [f"- Summary: {result.post_estimation.summary}"]
    for action in result.post_estimation.recommended_actions:
        lines.append(
            f"- {action.action}: priority {action.priority}; {action.rationale} "
            f"Claim limit: {action.claim_limit}"
        )
    return lines


def _format_passed(passed: dict[str, bool]) -> str:
    if not passed:
        return "none"
    return ", ".join(f"{key}={'pass' if value else 'fail'}" for key, value in passed.items())


def _escape_table(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")
