"""Run the local Causalpilot demo workflow."""

from __future__ import annotations

import json
from pathlib import Path

from .abt_builder import ABTBuilderAgent
from .formulation import FormulationRefinementRequest, FormulationRequest
from .providers import configured_provider_mode, default_formulation_agent, default_strategy_planner_agent
from .strategy_planner import StrategyPlanningRequest
from .warehouse import generate_ecommerce_warehouse
from .warehouse_discovery import WarehouseDiscoveryAgent
from .workflow import run_demo_study, write_study_suite


def main() -> None:
    output_dir = Path("outputs")
    formulation_agent = default_formulation_agent()
    strategy_agent = default_strategy_planner_agent()
    formulation_examples = [
        formulation_agent.draft(
            FormulationRequest(
                user_question="Did the loyalty discount launched in March increase repeat purchases among active customers?",
                business_context="ecommerce loyalty campaign",
                available_fields=[
                    "customer_id",
                    "discount_eligible",
                    "repeat_purchase",
                    "region",
                    "week",
                ],
            )
        ),
        formulation_agent.draft(
            FormulationRequest(
                user_question="这个折扣活动到底有没有用？",
                business_context="ecommerce loyalty campaign",
                available_fields=[
                    "customer_id",
                    "discount_eligible",
                    "repeat_purchase",
                    "revenue_per_customer",
                    "region",
                    "week",
                ],
            )
        ),
        formulation_agent.draft(
            FormulationRequest(
                user_question="Can you prove the onboarding program caused conversion to improve?",
                business_context="sales-led onboarding program",
                available_fields=[
                    "lead_id",
                    "white_glove_onboarding",
                    "paid_conversion_30d",
                    "sales_score",
                ],
            )
        ),
    ]
    governance_draft = formulation_agent.draft(
        FormulationRequest(
            user_question="治理策略是否伤害了商家？",
            business_context="marketplace merchant governance policy",
            available_fields=[
                "merchant_id",
                "policy_enforcement_flag",
                "gmv",
                "order_count",
                "merchant_churn",
                "complaint_rate",
                "margin",
                "date",
            ],
        )
    )
    governance_blocked = formulation_agent.refine(
        FormulationRefinementRequest(
            prior_draft=governance_draft,
            stakeholder_response="我也不知道，你自己看吧",
            available_fields=[
                "merchant_id",
                "policy_enforcement_flag",
                "gmv",
                "order_count",
                "merchant_churn",
                "complaint_rate",
                "margin",
                "date",
            ],
        )
    )
    formulation_examples.append(governance_blocked)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "formulation_examples.json").write_text(
        json.dumps([draft.to_dict() for draft in formulation_examples], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    warehouse = generate_ecommerce_warehouse()
    warehouse_profile = WarehouseDiscoveryAgent().profile(warehouse)
    abt_builder = ABTBuilderAgent()
    abt_plan = abt_builder.plan(warehouse_profile)
    materialized_abt = abt_builder.materialize(warehouse, abt_plan)
    (output_dir / "warehouse_profile.json").write_text(
        json.dumps(warehouse_profile.to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (output_dir / "abt_plan.json").write_text(
        json.dumps(abt_plan.to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (output_dir / "materialized_abt.json").write_text(
        json.dumps(
            {
                "data_structure": materialized_abt.data_structure,
                "unit_key": materialized_abt.unit_key,
                "treatment_key": materialized_abt.treatment_key,
                "outcome_key": materialized_abt.outcome_key,
                "covariate_keys": materialized_abt.covariate_keys,
                "row_count": len(materialized_abt.rows),
                "rows": materialized_abt.rows[:20],
                "notes": materialized_abt.notes,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    results = [
        run_demo_study(data_structure="panel", formulation_agent=formulation_agent, strategy_planner=strategy_agent),
        run_demo_study(
            "Did onboarding email variant B increase 14-day activation among new self-serve signups?",
            data_structure="experiment",
            formulation_agent=formulation_agent,
            strategy_planner=strategy_agent,
        ),
        run_demo_study(
            "Did onboarding email variant B increase 14-day activation after adjusting for signup covariates?",
            data_structure="experiment_adjusted",
            formulation_agent=formulation_agent,
            strategy_planner=strategy_agent,
        ),
        run_demo_study(
            "Did white-glove onboarding increase first-month paid conversion among qualified leads?",
            data_structure="cross_sectional",
            formulation_agent=formulation_agent,
            strategy_planner=strategy_agent,
        ),
        run_demo_study(
            "Did white-glove onboarding increase first-month paid conversion after adjusting for lead quality?",
            data_structure="cross_sectional_adjusted",
            formulation_agent=formulation_agent,
            strategy_planner=strategy_agent,
        ),
        run_demo_study(
            "Did the regional loyalty discount rollout increase weekly repeat purchase rate in the treated region?",
            data_structure="aggregate_panel",
            formulation_agent=formulation_agent,
            strategy_planner=strategy_agent,
        ),
        run_demo_study(
            "Did the sitewide merchandising campaign increase weekly GMV after launch?",
            data_structure="time_series",
            formulation_agent=formulation_agent,
            strategy_planner=strategy_agent,
        ),
    ]
    strategy_plans = [
        strategy_agent.plan(
            StrategyPlanningRequest(
                study_draft=formulation_examples[0],
                abt=result.abt,
                warehouse_profile=warehouse_profile,
            )
        )
        for result in results
    ]
    (output_dir / "strategy_plan_examples.json").write_text(
        json.dumps([plan.to_dict() for plan in strategy_plans], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    write_study_suite(results, output_dir)
    print(f"PROVIDER MODE: {configured_provider_mode()}")
    print("FORMULATION AGENT EXAMPLES")
    for draft in formulation_examples:
        print("-" * 72)
        print(f"Question: {draft.raw_question}")
        print(f"Status: {draft.draft_status}; can_estimate={draft.can_estimate}")
        if draft.blocked_reason:
            print(f"Blocked reason: {draft.blocked_reason}")
        if draft.clarifying_questions:
            print(f"First clarification: {draft.clarifying_questions[0].question}")
        if draft.scoping_recommendations:
            print(f"First scoping step: {draft.scoping_recommendations[0]}")
    print("WAREHOUSE DISCOVERY")
    print("-" * 72)
    print(f"Tables profiled: {', '.join(table.name for table in warehouse_profile.tables)}")
    print(f"Join paths inferred: {len(warehouse_profile.join_paths)}")
    print(f"Materialized ABT rows: {len(materialized_abt.rows)}")
    print("STRATEGY PLANNING")
    print("-" * 72)
    for plan in strategy_plans:
        print(f"{plan.data_structure}: {plan.estimator}; valid={plan.is_valid}")
    for result in results:
        print("=" * 72)
        print(f"{result.abt.data_structure.upper()} / {result.strategy.name}")
        print(result.stakeholder_report)
    print("Wrote formulation, warehouse, individual-level, aggregate, and time-series artifacts to outputs/.")


if __name__ == "__main__":
    main()
