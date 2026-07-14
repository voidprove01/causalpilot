"""ABT builder agent for multi-table ecommerce warehouse data."""

from __future__ import annotations

from collections import Counter, defaultdict
from statistics import mean
from typing import Any

from .models import ABTPlan, AnalyticalBaseTable, WarehouseProfile
from .warehouse import Warehouse


class ABTBuilderAgent:
    def plan(self, profile: WarehouseProfile) -> ABTPlan:
        table_names = {table.name for table in profile.tables}
        readiness = {
            "has_customers": "customers" in table_names,
            "has_orders": "orders" in table_names,
            "has_treatment": "discount_eligibility" in table_names,
            "has_customer_join_path": any(
                path.left_key == "customer_id" and path.right_key == "customer_id"
                for path in profile.join_paths
            ),
        }
        return ABTPlan(
            unit="customer_id",
            base_table="customers",
            treatment_source="discount_eligibility",
            treatment_definition="discount_eligible = 1 with eligible_week as treatment timestamp",
            outcome_source="orders",
            outcome_definition="repeat purchase indicator within 30 days / 4 weeks after eligibility",
            covariate_sources={
                "customers": ["customer_tenure_months", "region", "acquisition_channel", "loyalty_tier"],
                "orders": ["pre_order_count", "pre_gmv", "pre_avg_order_value"],
                "marketing_events": ["pre_marketing_touch_count"],
            },
            join_plan=[
                "customers left join discount_eligibility on customer_id",
                "customers left join pre-treatment order aggregates on customer_id",
                "customers left join post-treatment order outcome aggregates on customer_id",
                "orders optionally join merchants on merchant_id for merchant/category features",
            ],
            aggregation_plan=[
                "Aggregate orders before treatment_week into pre_order_count, pre_gmv, pre_avg_order_value.",
                "Aggregate orders after treatment_week through treatment_week + 4 into post_4w_order_count.",
                "Aggregate marketing_events before treatment_week into pre_marketing_touch_count.",
            ],
            leakage_checks=[
                "Customer covariates are static or measured before treatment.",
                "Order covariates only use order_week before treatment_week.",
                "Outcome only uses treatment_week <= order_week <= treatment_week + 4.",
                "Marketing covariates only use event_week before treatment_week.",
            ],
            readiness_checks=readiness,
        )

    def materialize(self, warehouse: Warehouse, plan: ABTPlan) -> AnalyticalBaseTable:
        customers = warehouse["customers"]
        orders_by_customer = _group_by(warehouse["orders"], "customer_id")
        events_by_customer = _group_by(warehouse["marketing_events"], "customer_id")
        eligibility_by_customer = {row["customer_id"]: row for row in warehouse["discount_eligibility"]}
        default_treatment_week = 7
        rows = []
        for customer in customers:
            customer_id = customer["customer_id"]
            eligibility = eligibility_by_customer.get(customer_id)
            treated = int(eligibility is not None and eligibility["discount_eligible"] == 1)
            treatment_week = eligibility["eligible_week"] if eligibility else default_treatment_week
            customer_orders = orders_by_customer.get(customer_id, [])
            pre_orders = [row for row in customer_orders if row["order_week"] < treatment_week]
            post_orders = [
                row
                for row in customer_orders
                if treatment_week <= row["order_week"] <= treatment_week + 4
            ]
            pre_events = [
                row
                for row in events_by_customer.get(customer_id, [])
                if row["event_week"] < treatment_week
            ]
            rows.append(
                {
                    "customer_id": customer_id,
                    "treated_group": treated,
                    "treatment_week": treatment_week,
                    "post_4w_repeat_purchase": int(len(post_orders) >= 1),
                    "pre_order_count": len(pre_orders),
                    "pre_gmv": round(sum(row["gmv"] for row in pre_orders), 2),
                    "pre_avg_order_value": round(mean([row["gmv"] for row in pre_orders]), 2) if pre_orders else 0,
                    "pre_marketing_touch_count": len(pre_events),
                    "customer_tenure_months": customer["customer_tenure_months"],
                    "region": customer["region"],
                    "acquisition_channel": customer["acquisition_channel"],
                    "loyalty_tier": customer["loyalty_tier"],
                    "dominant_pre_merchant_category": _dominant_pre_category(pre_orders, warehouse["merchants"]),
                }
            )
        return AnalyticalBaseTable(
            rows=rows,
            data_structure="cross_sectional",
            unit_key="customer_id",
            treatment_key="treated_group",
            outcome_key="post_4w_repeat_purchase",
            covariate_keys=[
                "pre_order_count",
                "pre_gmv",
                "pre_avg_order_value",
                "pre_marketing_touch_count",
                "customer_tenure_months",
            ],
            notes=[
                "Materialized customer-level ABT from multi-table ecommerce warehouse.",
                "All order and marketing covariates are aggregated before treatment_week to avoid leakage.",
            ],
        )


def _group_by(rows: list[dict[str, Any]], key: str) -> dict[Any, list[dict[str, Any]]]:
    groups: dict[Any, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[row[key]].append(row)
    return groups


def _dominant_pre_category(pre_orders: list[dict[str, Any]], merchants: list[dict[str, Any]]) -> str:
    if not pre_orders:
        return "none"
    category_by_merchant = {row["merchant_id"]: row["merchant_category"] for row in merchants}
    counts = Counter(category_by_merchant.get(row["merchant_id"], "unknown") for row in pre_orders)
    return counts.most_common(1)[0][0]
