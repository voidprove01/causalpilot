"""Post-estimation deep-dive recommendations.

This layer does not explain away treatment effects. It converts estimation
results into testable follow-up analyses when the effect is null, uncertain, or
operationally surprising.
"""

from __future__ import annotations

import math
from statistics import mean, pstdev
from typing import Any

from .models import AnalyticalBaseTable, DeepDiveAction, PostEstimationReport, StudyResult


class PostEstimationDeepDiveAgent:
    def investigate(self, result: StudyResult) -> PostEstimationReport:
        triggers = _trigger_reasons(result)
        actions: list[DeepDiveAction] = []
        if _ci_crosses_zero(result):
            actions.append(_power_mde_action(result))
        if _has_segment_candidates(result.abt):
            actions.append(_hte_action(result.abt, "uncertain or heterogeneous effect should be explored by segment"))
        if result.abt.data_structure in {"experiment", "experiment_adjusted"}:
            actions.append(_exposure_action(result.abt))
        if result.abt.data_structure in {"experiment", "experiment_adjusted", "time_series", "aggregate_panel"}:
            actions.append(_window_sensitivity_action(result.abt))
        if not all(result.diagnostics.passed.values()):
            actions.append(_diagnostic_failure_action(result))
        actions = _dedupe_and_sort(actions)
        if not triggers and actions:
            triggers.append("Routine post-estimation review for supported follow-up analyses.")
        return PostEstimationReport(
            triggered=bool(triggers or actions),
            trigger_reasons=triggers,
            recommended_actions=actions,
            summary=_summary(triggers, actions),
        )


def _trigger_reasons(result: StudyResult) -> list[str]:
    reasons = []
    if _ci_crosses_zero(result):
        reasons.append("Estimated interval includes zero; a null result may reflect low power or heterogeneous effects.")
    if abs(result.estimate.effect) < _near_zero_threshold(result):
        reasons.append("Point estimate is near zero relative to the outcome scale.")
    failed = [name for name, passed in result.diagnostics.passed.items() if not passed]
    if failed:
        reasons.append(f"Diagnostics failed: {', '.join(failed)}.")
    return reasons


def _ci_crosses_zero(result: StudyResult) -> bool:
    return result.estimate.ci_low <= 0 <= result.estimate.ci_high


def _near_zero_threshold(result: StudyResult) -> float:
    outcome = result.question.outcome.lower()
    if any(token in outcome for token in ["rate", "conversion", "activation", "purchase"]):
        return 0.01
    return max(abs(result.estimate.ci_high - result.estimate.ci_low) * 0.05, 1e-9)


def _power_mde_action(result: StudyResult) -> DeepDiveAction:
    mde = _approximate_mde_80_power(result.abt)
    details = {"mde_80_power": mde}
    if mde is not None:
        details["interpretation"] = f"Approximate 80% power MDE is {mde:.4f} outcome units."
    return DeepDiveAction(
        action="power_mde_check",
        trigger="effect interval includes zero",
        rationale="Quantify whether the study was powered to detect business-relevant effects before interpreting a null estimate.",
        required_fields=[result.abt.treatment_key, result.abt.outcome_key, result.abt.unit_key],
        priority=1,
        claim_limit="Do not interpret a null estimate as no effect until detectable effect size is compared with business MDE.",
        details=details,
    )


def _hte_action(abt: AnalyticalBaseTable, trigger: str) -> DeepDiveAction:
    segments = _segment_candidates(abt)
    return DeepDiveAction(
        action="subgroup_hte_scan",
        trigger=trigger,
        rationale="Check whether the average effect masks larger effects for pre-treatment segments.",
        required_fields=[abt.treatment_key, abt.outcome_key, *segments],
        priority=2,
        claim_limit="Treat subgroup findings as exploratory unless pre-specified or corrected for multiple testing.",
        details={"segments": segments, "minimum_subgroup_size": 30},
    )


def _exposure_action(abt: AnalyticalBaseTable) -> DeepDiveAction:
    exposure_candidates = [
        field
        for field in _all_fields(abt)
        if any(token in field.lower() for token in ["exposure", "delivered", "opened", "takeup", "compliance"])
    ]
    return DeepDiveAction(
        action="exposure_compliance_check",
        trigger="experiment estimate should be interpreted with actual exposure and compliance context",
        rationale="A null intent-to-treat effect can happen when assigned units did not actually receive or engage with treatment.",
        required_fields=[abt.treatment_key, abt.unit_key, *exposure_candidates],
        priority=3,
        claim_limit="Do not attribute a null effect to weak treatment content until exposure or compliance is checked.",
        details={"available_exposure_fields": exposure_candidates},
    )


def _window_sensitivity_action(abt: AnalyticalBaseTable) -> DeepDiveAction:
    time_fields = [field for field in _all_fields(abt) if field in {"week", "date", "timestamp", "post_period"}]
    return DeepDiveAction(
        action="outcome_window_sensitivity",
        trigger="effect may vary across short- and longer-run outcome windows",
        rationale="Test whether the selected outcome window is too short, too long, or misaligned with expected behavioral response.",
        required_fields=[abt.unit_key, abt.treatment_key, abt.outcome_key, *time_fields],
        priority=4,
        claim_limit="Window sensitivity is exploratory unless the primary outcome window was pre-specified.",
        details={"candidate_windows": ["7 days", "14 days", "30 days", "90 days"], "available_time_fields": time_fields},
    )


def _diagnostic_failure_action(result: StudyResult) -> DeepDiveAction:
    failed = [name for name, passed in result.diagnostics.passed.items() if not passed]
    return DeepDiveAction(
        action="diagnostic_failure_review",
        trigger="one or more reliability diagnostics failed",
        rationale="Identify whether the estimate is limited by balance, overlap, pretrend, placebo, or fit problems.",
        required_fields=[result.abt.treatment_key, result.abt.outcome_key, *result.abt.covariate_keys],
        priority=1,
        claim_limit="Use non-causal language until failed diagnostics are explained or remediated.",
        details={"failed_diagnostics": failed},
    )


def _approximate_mde_80_power(abt: AnalyticalBaseTable) -> float | None:
    treated = [row for row in abt.rows if row[abt.treatment_key] == 1]
    control = [row for row in abt.rows if row[abt.treatment_key] == 0]
    if not treated or not control:
        return None
    treated_outcomes = [float(row[abt.outcome_key]) for row in treated]
    control_outcomes = [float(row[abt.outcome_key]) for row in control]
    p = mean(treated_outcomes + control_outcomes)
    if 0 <= p <= 1:
        se = math.sqrt(p * (1 - p) * (1 / len(treated) + 1 / len(control)))
    else:
        pooled_sd = pstdev(treated_outcomes + control_outcomes) or 0.0
        se = pooled_sd * math.sqrt(1 / len(treated) + 1 / len(control))
    return 2.8 * se


def _has_segment_candidates(abt: AnalyticalBaseTable) -> bool:
    return bool(_segment_candidates(abt))


def _segment_candidates(abt: AnalyticalBaseTable) -> list[str]:
    candidates = []
    for key in abt.covariate_keys:
        values = {row.get(key) for row in abt.rows}
        if 2 <= len(values) <= 12:
            candidates.append(key)
    return candidates[:4]


def _all_fields(abt: AnalyticalBaseTable) -> list[str]:
    fields: list[str] = []
    for row in abt.rows[:20]:
        for key in row:
            if key not in fields:
                fields.append(key)
    return fields


def _dedupe_and_sort(actions: list[DeepDiveAction]) -> list[DeepDiveAction]:
    seen = set()
    deduped = []
    for action in sorted(actions, key=lambda item: item.priority):
        if action.action in seen:
            continue
        seen.add(action.action)
        deduped.append(action)
    return deduped[:4]


def _summary(triggers: list[str], actions: list[DeepDiveAction]) -> str:
    if not actions:
        return "No post-estimation deep-dive actions were triggered."
    return (
        f"Triggered {len(actions)} follow-up action(s): "
        + ", ".join(action.action for action in actions)
        + ". These are hypotheses to test, not causal explanations."
    )
