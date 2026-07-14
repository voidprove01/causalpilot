"""End-to-end causal workflow used by the Causalpilot demo.

The goal is not to replace expert judgment. The workflow makes causal reasoning
explicit, blocks unsupported claims, and records why a claim is or is not safe.
"""

from __future__ import annotations

import json
import math
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean, pstdev
from typing import Any

from .estimators import run_estimator
from .models import (
    AnalyticalBaseTable,
    BusinessQuestion,
    DataDiscovery,
    Diagnostics,
    IdentificationStrategy,
    ReliabilityGate,
    StrategyPlan,
    StudyDraft,
    StudyResult,
)
from .formulation import FormulationAgent, FormulationRequest, RuleBasedFormulationProvider
from .post_estimation import PostEstimationDeepDiveAgent
from .review_packet import render_review_packet
from .strategy_planner import StrategyPlannerAgent, StrategyPlanningRequest


DEMO_QUESTION = "Did the loyalty discount launched in March increase repeat purchases among active customers?"


def formulate_problem(question: str, data_structure: str = "panel") -> BusinessQuestion:
    """Convert a business question into a structured causal estimand."""

    if data_structure == "aggregate_panel":
        return BusinessQuestion(
            raw_question=question,
            treatment="regional rollout of loyalty discount",
            outcome="weekly repeat purchase rate",
            unit="region",
            population="served regions",
            decision="decide whether to roll out the policy to additional regions",
            estimand="ATT for treated aggregate unit",
        )
    if data_structure == "time_series":
        return BusinessQuestion(
            raw_question=question,
            treatment="sitewide merchandising campaign launch",
            outcome="weekly gross merchandise value",
            unit="sitewide business time series",
            population="all marketplace traffic",
            decision="decide whether to continue the sitewide campaign",
            estimand="post-intervention average impact",
        )
    if data_structure == "experiment":
        return BusinessQuestion(
            raw_question=question,
            treatment="assignment to onboarding email variant B",
            outcome="14-day activation rate",
            unit="new account",
            population="new self-serve signups eligible for onboarding email tests",
            decision="ship, iterate, or stop the onboarding email variant",
            estimand="ATE",
        )
    if data_structure == "experiment_adjusted":
        return BusinessQuestion(
            raw_question=question,
            treatment="assignment to onboarding email variant B",
            outcome="14-day activation rate",
            unit="new account",
            population="new self-serve signups eligible for onboarding email tests",
            decision="ship, iterate, or stop the onboarding email variant",
            estimand="covariate-adjusted ATE",
        )
    if data_structure == "cross_sectional":
        return BusinessQuestion(
            raw_question=question,
            treatment="receiving white-glove onboarding",
            outcome="first-month paid conversion",
            unit="sales lead",
            population="qualified small-business leads",
            decision="expand or narrow white-glove onboarding",
            estimand="ATT",
        )
    if data_structure == "cross_sectional_adjusted":
        return BusinessQuestion(
            raw_question=question,
            treatment="receiving white-glove onboarding",
            outcome="first-month paid conversion",
            unit="sales lead",
            population="qualified small-business leads",
            decision="expand or narrow white-glove onboarding",
            estimand="regression-adjusted ATE over observed lead population",
        )
    return BusinessQuestion(
        raw_question=question,
        treatment="eligibility for loyalty discount",
        outcome="30-day repeat purchase rate",
        unit="customer",
        population="active customers in served regions",
        decision="scale, revise, or stop the loyalty discount",
        estimand="ATT",
    )


def generate_experiment_data(seed: int = 13) -> list[dict[str, Any]]:
    """Create randomized A/B test data."""

    rng = random.Random(seed)
    rows = []
    for account_id in range(1, 501):
        plan_interest = 0.2 + (account_id % 8) / 12
        company_size = 5 + (account_id % 45)
        signup_intent = 0.1 + (account_id % 6) / 10
        treatment = int(rng.random() < 0.5)
        base_rate = 0.24 + 0.16 * plan_interest + 0.002 * company_size + 0.05 * signup_intent
        treatment_effect = 0.055 if treatment else 0
        activated = int(rng.random() < min(0.95, base_rate + treatment_effect))
        rows.append(
            {
                "account_id": f"A{account_id:04d}",
                "email_variant_b": treatment,
                "activated_14d": activated,
                "plan_interest": round(plan_interest, 3),
                "company_size": company_size,
                "signup_intent": round(signup_intent, 3),
                "signup_channel": ["organic", "paid", "referral"][account_id % 3],
                "randomization_unit": "account",
            }
        )
    return rows


def generate_cross_sectional_data(seed: int = 19) -> list[dict[str, Any]]:
    """Create observational cross-sectional data with visible confounding."""

    rng = random.Random(seed)
    rows = []
    for lead_id in range(1, 421):
        employee_count = 5 + (lead_id % 60)
        prior_engagement = 0.15 + (lead_id % 10) / 12
        sales_score = 0.2 + (lead_id % 7) / 9 + rng.gauss(0, 0.04)
        treatment_propensity = 0.18 + 0.38 * prior_engagement + 0.28 * sales_score
        treated = int(rng.random() < min(0.88, max(0.08, treatment_propensity)))
        base_rate = 0.10 + 0.0015 * employee_count + 0.18 * prior_engagement + 0.16 * sales_score
        treatment_effect = 0.065 if treated else 0
        converted = int(rng.random() < min(0.93, base_rate + treatment_effect))
        rows.append(
            {
                "lead_id": f"L{lead_id:04d}",
                "white_glove_onboarding": treated,
                "paid_conversion_30d": converted,
                "employee_count": employee_count,
                "prior_engagement": round(prior_engagement, 3),
                "sales_score": round(sales_score, 3),
                "industry": ["retail", "services", "software", "health"][lead_id % 4],
            }
        )
    return rows


def generate_aggregate_panel_data(seed: int = 29) -> list[dict[str, Any]]:
    """Create region-week data for a one-treated-unit synthetic control demo."""

    rng = random.Random(seed)
    regions = ["north", "south", "east", "west", "central", "coastal"]
    rows = []
    for week in range(1, 61):
        seasonal = 0.02 * math.sin(week / 4)
        for index, region in enumerate(regions):
            baseline = 0.23 + index * 0.012 + seasonal + 0.002 * week
            treated = int(region == "north" and week >= 45)
            treatment_effect = 0.055 if treated else 0
            rows.append(
                {
                    "region_id": region,
                    "week": week,
                    "treated_region": int(region == "north"),
                    "post_period": int(week >= 45),
                    "repeat_purchase_rate": round(baseline + treatment_effect + rng.gauss(0, 0.006), 4),
                    "regional_ad_spend": round(8000 + index * 400 + 120 * week + rng.gauss(0, 200), 2),
                }
            )
    return rows


def generate_time_series_data(seed: int = 37) -> list[dict[str, Any]]:
    """Create one treated aggregate time series with control covariates."""

    rng = random.Random(seed)
    rows = []
    for week in range(1, 85):
        seasonality = 3500 * math.sin(week / 5)
        search_index = 55 + 0.08 * week + 4 * math.sin(week / 6) + rng.gauss(0, 1.2)
        competitor_index = 42 + 0.03 * week + 3 * math.cos(week / 8) + rng.gauss(0, 1.0)
        post = int(week >= 65)
        campaign_effect = 9500 if post else 0
        weekly_gmv = (
            120000
            + 900 * week
            + 1800 * search_index
            - 950 * competitor_index
            + seasonality
            + campaign_effect
            + rng.gauss(0, 2500)
        )
        rows.append(
            {
                "series_id": "marketplace_total",
                "week": week,
                "post_period": post,
                "sitewide_campaign": post,
                "weekly_gmv": round(weekly_gmv, 2),
                "search_interest_index": round(search_index, 3),
                "competitor_price_index": round(competitor_index, 3),
            }
        )
    return rows


def generate_demo_panel(seed: int = 7) -> list[dict[str, Any]]:
    """Create a deterministic staggered rollout panel with known confounding."""

    rng = random.Random(seed)
    regions = ["north", "south", "east", "west"]
    acquisition_channels = ["organic", "paid", "partner"]
    rollout_week = {"north": 6, "south": 7, "east": 99, "west": 99}
    rows: list[dict[str, Any]] = []

    for customer_id in range(1, 241):
        region = regions[customer_id % len(regions)]
        channel = acquisition_channels[customer_id % len(acquisition_channels)]
        tenure_months = 2 + (customer_id % 30)
        baseline_spend = 35 + (customer_id % 11) * 7 + rng.gauss(0, 5)
        segment_score = 0.25 + (customer_id % 9) / 14
        customer_affinity = rng.gauss(0, 0.04)

        for week in range(1, 13):
            treated = int(week >= rollout_week[region])
            post = int(week >= 6)
            seasonal = 0.015 if week in {5, 6, 7, 8} else 0
            region_lift = 0.01 if region in {"north", "south"} else 0
            treatment_effect = 0.045 if treated else 0
            base_rate = (
                0.18
                + 0.002 * tenure_months
                + 0.0008 * baseline_spend
                + 0.04 * segment_score
                + region_lift
                + seasonal
                + customer_affinity
            )
            probability = min(0.92, max(0.02, base_rate + treatment_effect))
            repeat_purchase = int(rng.random() < probability)
            rows.append(
                {
                    "customer_id": f"C{customer_id:04d}",
                    "region": region,
                    "week": week,
                    "post_period": post,
                    "discount_eligible": treated,
                    "repeat_purchase": repeat_purchase,
                    "tenure_months": tenure_months,
                    "baseline_spend": round(baseline_spend, 2),
                    "segment_score": round(segment_score, 3),
                    "acquisition_channel": channel,
                }
            )
    return rows


def discover_data(rows: list[dict[str, Any]]) -> DataDiscovery:
    fields = list(rows[0].keys())
    missingness = {
        field: sum(1 for row in rows if row.get(field) in {None, ""}) / len(rows)
        for field in fields
    }
    return DataDiscovery(
        row_count=len(rows),
        fields=fields,
        missingness=missingness,
        candidate_treatment_fields=[
            field
            for field in fields
            if any(token in field for token in ["eligible", "treat", "variant", "onboarding"])
        ],
        candidate_outcome_fields=[
            field
            for field in fields
            if any(token in field for token in ["purchase", "outcome", "activated", "conversion", "gmv", "rate"])
        ],
        candidate_time_fields=[field for field in fields if field in {"week", "date", "timestamp"}],
        notes=[
            f"Detected fields: {', '.join(fields)}.",
            "No missingness found in demo data.",
        ],
    )


def build_abt(rows: list[dict[str, Any]]) -> AnalyticalBaseTable:
    by_customer: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_customer[row["customer_id"]].append(row)

    abt_rows: list[dict[str, Any]] = []
    for customer_id, customer_rows in by_customer.items():
        customer_rows = sorted(customer_rows, key=lambda row: row["week"])
        first = customer_rows[0]
        pre_rows = [row for row in customer_rows if row["week"] < 6]
        post_rows = [row for row in customer_rows if row["week"] >= 6]
        treated_group = int(any(row["discount_eligible"] for row in post_rows))
        abt_rows.append(
            {
                "customer_id": customer_id,
                "treated_group": treated_group,
                "pre_repeat_rate": mean(row["repeat_purchase"] for row in pre_rows),
                "post_repeat_rate": mean(row["repeat_purchase"] for row in post_rows),
                "outcome_delta": mean(row["repeat_purchase"] for row in post_rows)
                - mean(row["repeat_purchase"] for row in pre_rows),
                "tenure_months": first["tenure_months"],
                "baseline_spend": first["baseline_spend"],
                "segment_score": first["segment_score"],
                "region": first["region"],
                "acquisition_channel": first["acquisition_channel"],
            }
        )

    return AnalyticalBaseTable(
        rows=abt_rows,
        data_structure="panel",
        unit_key="customer_id",
        treatment_key="treated_group",
        outcome_key="outcome_delta",
        covariate_keys=["tenure_months", "baseline_spend", "segment_score"],
        notes=[
            "Constructed customer-level analytical base table with pre/post outcomes.",
            "Treatment is defined as eligibility during the post period, preserving pre-treatment covariates.",
        ],
    )


def build_experiment_abt(rows: list[dict[str, Any]]) -> AnalyticalBaseTable:
    return AnalyticalBaseTable(
        rows=[
            {
                "account_id": row["account_id"],
                "email_variant_b": row["email_variant_b"],
                "activated_14d": row["activated_14d"],
                "plan_interest": row["plan_interest"],
                "company_size": row["company_size"],
                "signup_intent": row["signup_intent"],
            }
            for row in rows
        ],
        data_structure="experiment",
        unit_key="account_id",
        treatment_key="email_variant_b",
        outcome_key="activated_14d",
        covariate_keys=["plan_interest", "company_size", "signup_intent"],
        notes=[
            "Constructed account-level experiment ABT.",
            "Treatment is randomized assignment to email variant B.",
        ],
    )


def build_regression_adjusted_experiment_abt(rows: list[dict[str, Any]]) -> AnalyticalBaseTable:
    abt = build_experiment_abt(rows)
    abt.data_structure = "experiment_adjusted"
    abt.notes.append("Regression adjustment controls pre-treatment signup intent, company size, and plan interest.")
    return abt


def build_cross_sectional_abt(rows: list[dict[str, Any]]) -> AnalyticalBaseTable:
    return AnalyticalBaseTable(
        rows=[
            {
                "lead_id": row["lead_id"],
                "white_glove_onboarding": row["white_glove_onboarding"],
                "paid_conversion_30d": row["paid_conversion_30d"],
                "employee_count": row["employee_count"],
                "prior_engagement": row["prior_engagement"],
                "sales_score": row["sales_score"],
            }
            for row in rows
        ],
        data_structure="cross_sectional",
        unit_key="lead_id",
        treatment_key="white_glove_onboarding",
        outcome_key="paid_conversion_30d",
        covariate_keys=["employee_count", "prior_engagement", "sales_score"],
        notes=[
            "Constructed lead-level observational ABT.",
            "Treatment is observed, so matching diagnostics are required before causal language.",
        ],
    )


def build_regression_adjusted_cross_sectional_abt(rows: list[dict[str, Any]]) -> AnalyticalBaseTable:
    abt = build_cross_sectional_abt(rows)
    abt.data_structure = "cross_sectional_adjusted"
    abt.notes.append("Regression adjustment controls observed pre-treatment lead quality covariates.")
    return abt


def build_aggregate_panel_abt(rows: list[dict[str, Any]]) -> AnalyticalBaseTable:
    return AnalyticalBaseTable(
        rows=[
            {
                "region_id": row["region_id"],
                "week": row["week"],
                "treated_region": row["treated_region"],
                "post_period": row["post_period"],
                "repeat_purchase_rate": row["repeat_purchase_rate"],
                "regional_ad_spend": row["regional_ad_spend"],
            }
            for row in rows
        ],
        data_structure="aggregate_panel",
        unit_key="region_id",
        treatment_key="treated_region",
        outcome_key="repeat_purchase_rate",
        covariate_keys=["regional_ad_spend"],
        notes=[
            "Constructed region-week aggregate panel for synthetic control.",
            "One treated region is compared to a weighted synthetic donor pool.",
        ],
    )


def build_time_series_abt(rows: list[dict[str, Any]]) -> AnalyticalBaseTable:
    return AnalyticalBaseTable(
        rows=[
            {
                "series_id": row["series_id"],
                "week": row["week"],
                "post_period": row["post_period"],
                "sitewide_campaign": row["sitewide_campaign"],
                "weekly_gmv": row["weekly_gmv"],
                "search_interest_index": row["search_interest_index"],
                "competitor_price_index": row["competitor_price_index"],
            }
            for row in rows
        ],
        data_structure="time_series",
        unit_key="series_id",
        treatment_key="sitewide_campaign",
        outcome_key="weekly_gmv",
        covariate_keys=["search_interest_index", "competitor_price_index"],
        notes=[
            "Constructed sitewide aggregate time series for causal-impact style modeling.",
            "Pre-period trend and control covariates predict the counterfactual post-period outcome.",
        ],
    )


def select_identification_strategy(
    question: BusinessQuestion,
    rows: list[dict[str, Any]],
    data_structure: str = "",
) -> IdentificationStrategy:
    fields = set(rows[0].keys())
    if data_structure == "experiment_adjusted":
        return IdentificationStrategy(
            name="Regression-adjusted experiment",
            estimator="regression_adjusted_experiment",
            rationale=(
                "Treatment is randomized, and pre-treatment covariates are used to improve precision "
                "and correct any small chance imbalances across arms."
            ),
            assumptions=[
                "Random assignment was implemented as designed.",
                "Covariates used for adjustment are measured before treatment.",
                "Outcome model is adequate for precision adjustment.",
                "No interference or differential attrition across arms.",
            ],
            estimand=question.estimand,
        )
    if data_structure == "cross_sectional_adjusted":
        return IdentificationStrategy(
            name="Regression-adjusted observational",
            estimator="regression_adjusted_observational",
            rationale=(
                "Treatment is observational, so the outcome is adjusted for observed pre-treatment "
                "lead quality covariates instead of relying on an unadjusted comparison."
            ),
            assumptions=[
                "All material confounders are observed before treatment.",
                "Functional form is adequate for the outcome adjustment model.",
                "Treatment and comparison groups have sufficient overlap.",
                "No post-treatment variables are included as covariates.",
            ],
            estimand=question.estimand,
        )
    if {"region_id", "repeat_purchase_rate", "treated_region", "post_period"}.issubset(fields):
        treated_regions = {row["region_id"] for row in rows if row["treated_region"] == 1}
        control_regions = {row["region_id"] for row in rows if row["treated_region"] == 0}
        pre_periods = {row["week"] for row in rows if row["post_period"] == 0}
        if len(treated_regions) == 1 and len(control_regions) >= 3 and len(pre_periods) >= 20:
            return IdentificationStrategy(
                name="Synthetic control",
                estimator="synthetic_control",
                rationale=(
                    "The data are aggregate region-week observations with one treated region, "
                    "multiple untreated donor regions, and a long pre-treatment period."
                ),
                assumptions=[
                    "A weighted combination of donor regions matches the treated region before treatment.",
                    "Donor regions are not exposed to the treatment.",
                    "No spillovers from the treated region to donor regions.",
                    "No concurrent shocks uniquely affecting the treated region at rollout.",
                ],
                estimand=question.estimand,
            )
    if {"series_id", "weekly_gmv", "sitewide_campaign", "post_period"}.issubset(fields):
        pre_periods = [row for row in rows if row["post_period"] == 0]
        if len({row["series_id"] for row in rows}) == 1 and len(pre_periods) >= 30:
            return IdentificationStrategy(
                name="Bayesian structural time series",
                estimator="bsts_causal_impact",
                rationale=(
                    "The data contain one aggregate treated time series with pre-period history and "
                    "control covariates, so a causal-impact style counterfactual forecast is appropriate."
                ),
                assumptions=[
                    "Pre-period relationship between treated series and controls is stable.",
                    "Control covariates are not affected by the treatment.",
                    "No major concurrent shocks occur at the intervention date.",
                    "Trend and seasonality are sufficiently captured by the pre-period model.",
                ],
                estimand=question.estimand,
            )
    if {"email_variant_b", "randomization_unit", "activated_14d"}.issubset(fields):
        return IdentificationStrategy(
            name="Randomized experiment",
            estimator="difference_in_means",
            rationale="Treatment was assigned by an experiment, so the primary estimand is the difference in mean outcomes.",
            assumptions=[
                "Random assignment was implemented as designed.",
                "No sample-ratio mismatch or differential attrition.",
                "No interference between experimental units.",
                "Outcome window is identical across treatment arms.",
            ],
            estimand=question.estimand,
        )
    if {"white_glove_onboarding", "paid_conversion_30d"}.issubset(fields):
        return IdentificationStrategy(
            name="Nearest-neighbor matching",
            estimator="nearest_neighbor_matching",
            rationale=(
                "The treatment is observational, so treated leads are compared with nearest controls "
                "on pre-treatment lead quality covariates."
            ),
            assumptions=[
                "All material confounders used in treatment assignment are observed.",
                "Treated and control leads have sufficient covariate overlap.",
                "Matching uses only pre-treatment covariates.",
                "No spillovers between leads.",
            ],
            estimand=question.estimand,
        )
    has_panel = {"customer_id", "week", "post_period"}.issubset(rows[0].keys())
    has_staggered_rollout = len({row["region"] for row in rows if row["discount_eligible"]}) > 1
    if has_panel and has_staggered_rollout:
        return IdentificationStrategy(
            name="Difference-in-differences",
            estimator="difference_in_differences",
            rationale=(
                "The discount rolled out by region over time, leaving not-yet-treated regions "
                "as a comparison group for pre/post changes."
            ),
            assumptions=[
                "Parallel pre-treatment trends between treated and comparison regions.",
                "No anticipation before eligibility starts.",
                "No spillovers from eligible regions into comparison regions.",
                "Stable composition of active customers across pre and post windows.",
            ],
            estimand=question.estimand,
        )
    return IdentificationStrategy(
        name="Nearest-neighbor matching",
        estimator="nearest_neighbor_matching",
        rationale="Fallback strategy when panel timing is insufficient for a rollout design.",
        assumptions=[
            "All material confounders are observed before treatment.",
            "Treatment and comparison units have sufficient covariate overlap.",
        ],
        estimand=question.estimand,
    )


def _standardized_mean_difference(treated: list[float], control: list[float]) -> float:
    pooled_sd = math.sqrt((pstdev(treated) ** 2 + pstdev(control) ** 2) / 2)
    if pooled_sd == 0:
        return 0
    return abs(mean(treated) - mean(control)) / pooled_sd


def run_diagnostics(rows: list[dict[str, Any]], abt: AnalyticalBaseTable) -> Diagnostics:
    if abt.data_structure == "aggregate_panel":
        return _run_aggregate_panel_diagnostics(abt)
    if abt.data_structure == "time_series":
        return _run_time_series_diagnostics(abt)
    treated = [row for row in abt.rows if row[abt.treatment_key] == 1]
    control = [row for row in abt.rows if row[abt.treatment_key] == 0]
    balance_treated = treated
    balance_control = control
    if abt.data_structure in {"cross_sectional", "cross_sectional_adjusted"}:
        balance_treated, balance_control = _matched_balance_groups(treated, control, abt)
    smds = [
        _standardized_mean_difference(
            [float(row[covariate]) for row in balance_treated],
            [float(row[covariate]) for row in balance_control],
        )
        for covariate in abt.covariate_keys
    ]
    if abt.data_structure == "panel":
        pre_early = [row for row in rows if row["week"] in {1, 2, 3}]
        pre_late = [row for row in rows if row["week"] in {4, 5}]

        def group_rate(source: list[dict[str, Any]], treated_region: bool) -> float:
            selected = [
                row["repeat_purchase"]
                for row in source
                if (row["region"] in {"north", "south"}) == treated_region
            ]
            return mean(selected)

        treated_pre_change = group_rate(pre_late, True) - group_rate(pre_early, True)
        control_pre_change = group_rate(pre_late, False) - group_rate(pre_early, False)
        pretrend_gap = abs(treated_pre_change - control_pre_change)
        placebo_effect = pretrend_gap
    elif abt.data_structure in {"experiment", "experiment_adjusted"}:
        pretrend_gap = 0
        placebo_effect = 0
    else:
        pretrend_gap = 0
        placebo_effect = 0
    overlap_score = min(len(treated), len(control)) / max(len(treated), len(control))
    max_smd = max(smds)
    passed = {
        "balance": max_smd < (0.35 if abt.data_structure in {"cross_sectional", "cross_sectional_adjusted"} else 0.25),
        "pretrend": pretrend_gap < 0.04,
        "placebo": placebo_effect < 0.04,
        "overlap": overlap_score > 0.65,
    }
    notes = [
        f"Max standardized mean difference across numeric covariates: {max_smd:.3f}.",
        f"Pre-period placebo gap: {placebo_effect:.3f}.",
        f"Treated/control overlap score: {overlap_score:.3f}.",
        f"Data structure: {abt.data_structure}.",
    ]
    return Diagnostics(
        max_standardized_mean_difference=max_smd,
        placebo_effect=placebo_effect,
        overlap_score=overlap_score,
        pretrend_gap=pretrend_gap,
        passed=passed,
        notes=notes,
    )


def _run_aggregate_panel_diagnostics(abt: AnalyticalBaseTable) -> Diagnostics:
    treated_unit = next(row[abt.unit_key] for row in abt.rows if row[abt.treatment_key] == 1)
    control_units = sorted({row[abt.unit_key] for row in abt.rows if row[abt.unit_key] != treated_unit})
    pre_rows = [row for row in abt.rows if row["post_period"] == 0]
    weights = _simple_synthetic_weights(pre_rows, treated_unit, control_units, abt)
    pre_gaps = []
    for week in sorted({row["week"] for row in pre_rows}):
        treated_outcome = next(
            row[abt.outcome_key]
            for row in pre_rows
            if row[abt.unit_key] == treated_unit and row["week"] == week
        )
        synthetic_outcome = sum(
            weights[unit]
            * next(
                row[abt.outcome_key]
                for row in pre_rows
                if row[abt.unit_key] == unit and row["week"] == week
            )
            for unit in control_units
        )
        pre_gaps.append(treated_outcome - synthetic_outcome)
    pre_rmse = math.sqrt(mean(gap**2 for gap in pre_gaps))
    placebo_effect = abs(mean(pre_gaps[-8:]) - mean(pre_gaps[:8]))
    passed = {
        "pre_period_fit": pre_rmse < 0.025,
        "placebo": placebo_effect < 0.025,
        "donor_pool": len(control_units) >= 3,
        "pre_period_length": len({row["week"] for row in pre_rows}) >= 20,
    }
    return Diagnostics(
        max_standardized_mean_difference=pre_rmse,
        placebo_effect=placebo_effect,
        overlap_score=len(control_units),
        pretrend_gap=pre_rmse,
        passed=passed,
        notes=[
            f"Synthetic-control pre-period RMSE: {pre_rmse:.3f}.",
            f"Pre-period placebo drift: {placebo_effect:.3f}.",
            f"Donor pool size: {len(control_units)}.",
            "Data structure: aggregate_panel.",
        ],
    )


def _run_time_series_diagnostics(abt: AnalyticalBaseTable) -> Diagnostics:
    pre_rows = [row for row in abt.rows if row["post_period"] == 0]
    post_rows = [row for row in abt.rows if row["post_period"] == 1]
    predictors = ["week"] + abt.covariate_keys
    coefficients = _local_ols(pre_rows, abt.outcome_key, predictors)
    residuals = [
        row[abt.outcome_key]
        - (coefficients[0] + sum(coefficients[index + 1] * float(row[key]) for index, key in enumerate(predictors)))
        for row in pre_rows
    ]
    residual_sd = pstdev(residuals) or 0.001
    residual_scale = residual_sd / mean(row[abt.outcome_key] for row in pre_rows)
    passed = {
        "pre_period_length": len(pre_rows) >= 30,
        "post_period_length": len(post_rows) >= 4,
        "pre_period_fit": residual_scale < 0.05,
        "control_covariates": len(abt.covariate_keys) >= 2,
    }
    return Diagnostics(
        max_standardized_mean_difference=residual_scale,
        placebo_effect=abs(mean(residuals[-8:])) / mean(row[abt.outcome_key] for row in pre_rows),
        overlap_score=len(abt.covariate_keys),
        pretrend_gap=residual_scale,
        passed=passed,
        notes=[
            f"Pre-period residual scale: {residual_scale:.3f}.",
            f"Pre-period rows: {len(pre_rows)}; post-period rows: {len(post_rows)}.",
            f"Control covariates: {', '.join(abt.covariate_keys)}.",
            "Data structure: time_series.",
        ],
    )


def _matched_balance_groups(
    treated: list[dict[str, Any]],
    control: list[dict[str, Any]],
    abt: AnalyticalBaseTable,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    stats = {}
    for key in abt.covariate_keys:
        values = [float(row[key]) for row in treated + control]
        stats[key] = (mean(values), pstdev(values) or 1)

    def distance(left: dict[str, Any], right: dict[str, Any]) -> float:
        return math.sqrt(
            sum(
                (
                    (float(left[key]) - stats[key][0]) / stats[key][1]
                    - (float(right[key]) - stats[key][0]) / stats[key][1]
                )
                ** 2
                for key in abt.covariate_keys
            )
        )

    matched_controls = [min(control, key=lambda candidate: distance(treated_row, candidate)) for treated_row in treated]
    return treated, matched_controls


def build_reliability_gates(
    question: BusinessQuestion,
    discovery: DataDiscovery,
    abt: AnalyticalBaseTable,
    strategy: IdentificationStrategy,
    estimate,
    diagnostics: Diagnostics,
) -> list[ReliabilityGate]:
    allowed_strategy = {
        "panel": "Difference-in-differences",
        "experiment": "Randomized experiment",
        "experiment_adjusted": "Regression-adjusted experiment",
        "cross_sectional": "Nearest-neighbor matching",
        "cross_sectional_adjusted": "Regression-adjusted observational",
        "aggregate_panel": "Synthetic control",
        "time_series": "Bayesian structural time series",
    }[abt.data_structure]
    min_rows = 30 if abt.data_structure in {"aggregate_panel", "time_series"} else 50
    min_covariates = 1 if abt.data_structure == "aggregate_panel" else 2 if abt.data_structure == "time_series" else 3
    return [
        ReliabilityGate(
            "Problem formulation",
            all([question.treatment, question.outcome, question.unit, question.population, question.estimand]),
            f"Estimand is {question.estimand} for {question.population}.",
        ),
        ReliabilityGate(
            "Data discovery",
            discovery.row_count > 0 and not any(rate > 0.05 for rate in discovery.missingness.values()),
            f"Profiled {discovery.row_count} rows across {len(discovery.fields)} fields.",
        ),
        ReliabilityGate(
            "ABT construction",
            len(abt.rows) > min_rows and len(abt.covariate_keys) >= min_covariates,
            f"Built {len(abt.rows)} {abt.data_structure} rows with {len(abt.covariate_keys)} covariates.",
        ),
        ReliabilityGate(
            "Identification strategy",
            strategy.name == allowed_strategy and len(strategy.assumptions) >= 3,
            strategy.rationale,
        ),
        ReliabilityGate(
            "Diagnostics",
            all(diagnostics.passed.values()),
            "; ".join(diagnostics.notes),
        ),
        ReliabilityGate(
            "Uncertainty communication",
            estimate.ci_low < estimate.effect < estimate.ci_high,
            f"Bootstrap 95% interval: {estimate.ci_low:.3f} to {estimate.ci_high:.3f}.",
        ),
    ]


def build_report(result: StudyResult) -> str:
    gates_pass = all(gate.passed for gate in result.reliability_gates)
    verb = "increased" if gates_pass else "is associated with"
    claim = "Causal conclusion" if gates_pass else "Causal claim blocked"
    effect_text = _format_effect(result)
    post_estimation_text = ""
    if result.post_estimation and result.post_estimation.recommended_actions:
        post_estimation_text = (
            "\nPost-estimation follow-up:\n"
            + "\n".join(
                f"- {action.action}: {action.rationale}"
                for action in result.post_estimation.recommended_actions[:3]
            )
            + "\n"
        )
    return (
        f"{claim}\n\n"
        f"Question: {result.question.raw_question}\n\n"
        f"Decision: {result.question.decision}.\n\n"
        f"Finding: {result.question.treatment} {verb} {result.question.outcome} by {effect_text}.\n\n"
        f"Design: {result.strategy.name}. {result.strategy.rationale}\n\n"
        f"Estimator: {result.strategy.estimator}.\n\n"
        f"Reliability: {result.claim_strength}. "
        f"{'All required gates passed.' if gates_pass else 'One or more gates failed; use non-causal language.'}\n\n"
        "Key diagnostics:\n"
        f"- Max standardized mean difference: {result.diagnostics.max_standardized_mean_difference:.3f}\n"
        f"- Pretrend gap: {result.diagnostics.pretrend_gap:.3f}\n"
        f"- Placebo effect: {result.diagnostics.placebo_effect:.3f}\n"
        f"- Overlap score: {result.diagnostics.overlap_score:.3f}\n"
        f"{post_estimation_text}"
    )


def _format_effect(result: StudyResult) -> str:
    outcome = result.question.outcome.lower()
    if any(token in outcome for token in ["rate", "conversion", "activation", "purchase"]):
        return (
            f"{result.estimate.effect * 100:.1f} percentage points "
            f"(95% interval: {result.estimate.ci_low * 100:.1f} to {result.estimate.ci_high * 100:.1f})"
        )
    return (
        f"{result.estimate.effect:,.1f} units "
        f"(95% interval: {result.estimate.ci_low:,.1f} to {result.estimate.ci_high:,.1f})"
    )


def run_demo_study(
    question_text: str = DEMO_QUESTION,
    data_structure: str = "panel",
    formulation_agent: FormulationAgent | None = None,
    strategy_planner: StrategyPlannerAgent | None = None,
) -> StudyResult:
    if data_structure == "panel":
        rows = generate_demo_panel()
        abt_builder = build_abt
    elif data_structure == "aggregate_panel":
        rows = generate_aggregate_panel_data()
        abt_builder = build_aggregate_panel_abt
    elif data_structure == "time_series":
        rows = generate_time_series_data()
        abt_builder = build_time_series_abt
    elif data_structure == "experiment":
        rows = generate_experiment_data()
        abt_builder = build_experiment_abt
    elif data_structure == "experiment_adjusted":
        rows = generate_experiment_data()
        abt_builder = build_regression_adjusted_experiment_abt
    elif data_structure == "cross_sectional":
        rows = generate_cross_sectional_data()
        abt_builder = build_cross_sectional_abt
    elif data_structure == "cross_sectional_adjusted":
        rows = generate_cross_sectional_data()
        abt_builder = build_regression_adjusted_cross_sectional_abt
    else:
        raise ValueError(f"Unsupported data structure: {data_structure}")

    discovery = discover_data(rows)
    abt = abt_builder(rows)
    draft = _draft_study(question_text, data_structure, rows, formulation_agent)
    question = (
        _business_question_from_draft(draft, question_text, data_structure)
        if formulation_agent
        else formulate_problem(question_text, data_structure=data_structure)
    )
    if strategy_planner:
        plan = strategy_planner.plan(StrategyPlanningRequest(study_draft=draft, abt=abt))
        if not plan.is_valid:
            raise ValueError(f"Strategy planner returned an invalid plan: {plan.validation_errors}")
        strategy = _identification_strategy_from_plan(plan, question)
    else:
        strategy = select_identification_strategy(question, rows, data_structure=data_structure)
    estimate = run_estimator(strategy.name, abt)
    diagnostics = run_diagnostics(rows, abt)
    gates = build_reliability_gates(question, discovery, abt, strategy, estimate, diagnostics)
    claim_strength = "causal, assumptions documented" if all(gate.passed for gate in gates) else "directional only"
    result = StudyResult(
        question=question,
        data_discovery=discovery,
        abt=abt,
        strategy=strategy,
        estimate=estimate,
        diagnostics=diagnostics,
        reliability_gates=gates,
        claim_strength=claim_strength,
    )
    result.post_estimation = PostEstimationDeepDiveAgent().investigate(result)
    result.stakeholder_report = build_report(result)
    return result


def _draft_study(
    question_text: str,
    data_structure: str,
    rows: list[dict[str, Any]],
    formulation_agent: FormulationAgent | None,
) -> StudyDraft:
    agent = formulation_agent or FormulationAgent(provider=RuleBasedFormulationProvider())
    return agent.draft(
        FormulationRequest(
            user_question=question_text,
            business_context=_business_context_for(data_structure),
            available_fields=list(rows[0].keys()),
        )
    )


def _business_question_from_draft(draft: StudyDraft, question_text: str, data_structure: str) -> BusinessQuestion:
    fallback = formulate_problem(question_text, data_structure=data_structure)
    return BusinessQuestion(
        raw_question=question_text,
        treatment=_top_candidate_value(draft.treatment_candidates, fallback.treatment),
        outcome=_top_candidate_value(draft.outcome_candidates, fallback.outcome),
        unit=_top_candidate_value(draft.unit_candidates, fallback.unit),
        population=_top_candidate_value(draft.population_candidates, fallback.population),
        decision=_top_candidate_value(draft.decision_candidates, fallback.decision),
        estimand=fallback.estimand,
    )


def _identification_strategy_from_plan(plan: StrategyPlan, question: BusinessQuestion) -> IdentificationStrategy:
    return IdentificationStrategy(
        name=plan.recommended_strategy,
        estimator=plan.estimator,
        rationale=plan.reasoning_summary,
        assumptions=plan.required_assumptions,
        estimand=question.estimand,
    )


def _top_candidate_value(candidates: list[Any], fallback: str) -> str:
    if not candidates:
        return fallback
    return max(candidates, key=lambda candidate: candidate.confidence).value or fallback


def _business_context_for(data_structure: str) -> str:
    return {
        "panel": "ecommerce loyalty discount rollout with customer-week panel data",
        "experiment": "self-serve signup onboarding A/B experiment",
        "experiment_adjusted": "self-serve signup onboarding A/B experiment with pre-treatment covariates",
        "cross_sectional": "sales-led onboarding program with observational lead data",
        "cross_sectional_adjusted": "sales-led onboarding program with observed lead-quality controls",
        "aggregate_panel": "regional ecommerce policy rollout with aggregate region-week data",
        "time_series": "sitewide ecommerce campaign with aggregate time-series data",
    }.get(data_structure, "causal analytics study")


def write_outputs(result: StudyResult, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "demo_study.json").write_text(json.dumps(result.to_dict(), indent=2), encoding="utf-8")
    (output_dir / "demo_report.md").write_text(result.stakeholder_report, encoding="utf-8")
    (output_dir / "demo_review_packet.md").write_text(render_review_packet(result), encoding="utf-8")


def write_study_suite(results: list[StudyResult], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for result in results:
        slug = result.abt.data_structure
        (output_dir / f"{slug}_study.json").write_text(json.dumps(result.to_dict(), indent=2), encoding="utf-8")
        (output_dir / f"{slug}_report.md").write_text(result.stakeholder_report, encoding="utf-8")
        (output_dir / f"{slug}_review_packet.md").write_text(render_review_packet(result), encoding="utf-8")
    # Keep the original UI contract pointed at the panel/DiD demo when present.
    panel_result = next((result for result in results if result.abt.data_structure == "panel"), None)
    if panel_result:
        write_outputs(panel_result, output_dir)


def _simple_synthetic_weights(
    pre_rows: list[dict[str, Any]],
    treated_unit: Any,
    control_units: list[Any],
    abt: AnalyticalBaseTable,
) -> dict[Any, float]:
    treated_series = {
        row["week"]: row[abt.outcome_key]
        for row in pre_rows
        if row[abt.unit_key] == treated_unit
    }
    inverse_errors = {}
    for unit in control_units:
        control_series = {
            row["week"]: row[abt.outcome_key]
            for row in pre_rows
            if row[abt.unit_key] == unit
        }
        shared_weeks = sorted(set(treated_series) & set(control_series))
        rmse = math.sqrt(
            mean((treated_series[week] - control_series[week]) ** 2 for week in shared_weeks)
        )
        inverse_errors[unit] = 1 / ((rmse + 0.001) ** 2)
    total = sum(inverse_errors.values())
    return {unit: value / total for unit, value in inverse_errors.items()}


def _local_ols(rows: list[dict[str, Any]], outcome_key: str, predictors: list[str]) -> list[float]:
    matrix = []
    target = []
    for row in rows:
        matrix.append([1.0] + [float(row[key]) for key in predictors])
        target.append(float(row[outcome_key]))
    p = len(matrix[0])
    xtx = [[0.0 for _ in range(p)] for _ in range(p)]
    xty = [0.0 for _ in range(p)]
    for row, y in zip(matrix, target):
        for i in range(p):
            xty[i] += row[i] * y
            for j in range(p):
                xtx[i][j] += row[i] * row[j]
    for i in range(p):
        xtx[i][i] += 1e-6
    return _local_solve(xtx, xty)


def _local_solve(matrix: list[list[float]], vector: list[float]) -> list[float]:
    n = len(vector)
    augmented = [row[:] + [vector[index]] for index, row in enumerate(matrix)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda row: abs(augmented[row][col]))
        augmented[col], augmented[pivot] = augmented[pivot], augmented[col]
        pivot_value = augmented[col][col] or 1e-9
        augmented[col] = [value / pivot_value for value in augmented[col]]
        for row in range(n):
            if row == col:
                continue
            factor = augmented[row][col]
            augmented[row] = [
                value - factor * augmented[col][idx]
                for idx, value in enumerate(augmented[row])
            ]
    return [row[-1] for row in augmented]
