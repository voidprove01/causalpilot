"""Synthetic multi-table ecommerce warehouse for ABT discovery demos."""

from __future__ import annotations

import random
from typing import Any


Warehouse = dict[str, list[dict[str, Any]]]


def generate_ecommerce_warehouse(seed: int = 31) -> Warehouse:
    """Create a deterministic local warehouse with realistic table grains."""

    rng = random.Random(seed)
    customers = []
    merchants = []
    discount_eligibility = []
    orders = []
    marketing_events = []
    regions = ["north", "south", "east", "west"]
    channels = ["organic", "paid", "partner"]
    categories = ["grocery", "apparel", "electronics", "home"]

    for merchant_id in range(1, 25):
        merchants.append(
            {
                "merchant_id": f"M{merchant_id:03d}",
                "merchant_category": categories[merchant_id % len(categories)],
                "merchant_region": regions[merchant_id % len(regions)],
                "merchant_tenure_months": 6 + merchant_id % 36,
            }
        )

    for customer_id in range(1, 241):
        region = regions[customer_id % len(regions)]
        customers.append(
            {
                "customer_id": f"C{customer_id:04d}",
                "signup_week": 1 + customer_id % 18,
                "region": region,
                "acquisition_channel": channels[customer_id % len(channels)],
                "customer_tenure_months": 3 + customer_id % 30,
                "loyalty_tier": ["bronze", "silver", "gold"][customer_id % 3],
            }
        )
        if region in {"north", "south"}:
            eligible_week = 7 if region == "north" else 8
            discount_eligibility.append(
                {
                    "eligibility_id": f"E{customer_id:04d}",
                    "customer_id": f"C{customer_id:04d}",
                    "campaign_id": "LOYALTY_Q2",
                    "eligible_week": eligible_week,
                    "discount_eligible": 1,
                }
            )

        for week in range(1, 15):
            marketing_events.append(
                {
                    "event_id": f"V{customer_id:04d}_{week:02d}",
                    "customer_id": f"C{customer_id:04d}",
                    "event_week": week,
                    "event_type": ["email_open", "site_visit", "push_click"][(customer_id + week) % 3],
                }
            )
            baseline_order_probability = 0.16 + 0.01 * (customer_id % 5)
            post_discount_lift = 0.08 if region in {"north", "south"} and week >= (7 if region == "north" else 8) else 0
            if rng.random() < baseline_order_probability + post_discount_lift:
                order_id = f"O{len(orders) + 1:05d}"
                orders.append(
                    {
                        "order_id": order_id,
                        "customer_id": f"C{customer_id:04d}",
                        "merchant_id": f"M{1 + (customer_id + week) % 24:03d}",
                        "order_week": week,
                        "gmv": round(18 + rng.random() * 120 + (customer_id % 8) * 5, 2),
                        "order_status": "completed",
                    }
                )

    return {
        "customers": customers,
        "merchants": merchants,
        "orders": orders,
        "discount_eligibility": discount_eligibility,
        "marketing_events": marketing_events,
    }
