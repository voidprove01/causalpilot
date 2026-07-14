import unittest

from causal_agent.abt_builder import ABTBuilderAgent
from causal_agent.warehouse import generate_ecommerce_warehouse
from causal_agent.warehouse_discovery import WarehouseDiscoveryAgent


class WarehouseDiscoveryTest(unittest.TestCase):
    def setUp(self):
        self.warehouse = generate_ecommerce_warehouse()
        self.profile = WarehouseDiscoveryAgent().profile(self.warehouse)

    def test_profiles_core_ecommerce_tables(self):
        table_names = {table.name for table in self.profile.tables}
        self.assertEqual(
            table_names,
            {"customers", "merchants", "orders", "discount_eligibility", "marketing_events"},
        )
        customers = next(table for table in self.profile.tables if table.name == "customers")
        orders = next(table for table in self.profile.tables if table.name == "orders")
        discount = next(table for table in self.profile.tables if table.name == "discount_eligibility")
        self.assertEqual(customers.grain, "customer dimension")
        self.assertEqual(orders.grain, "order-level event table")
        self.assertIn("discount_eligible", discount.treatment_candidates)

    def test_infers_customer_join_paths(self):
        joins = {
            (path.left_table, path.right_table, path.left_key, path.right_key)
            for path in self.profile.join_paths
        }
        self.assertIn(("customers", "orders", "customer_id", "customer_id"), joins)
        self.assertIn(("customers", "discount_eligibility", "customer_id", "customer_id"), joins)
        self.assertIn(("customers", "marketing_events", "customer_id", "customer_id"), joins)

    def test_abt_plan_and_materialization_are_leakage_aware(self):
        builder = ABTBuilderAgent()
        plan = builder.plan(self.profile)
        abt = builder.materialize(self.warehouse, plan)
        self.assertTrue(all(plan.readiness_checks.values()))
        self.assertEqual(abt.unit_key, "customer_id")
        self.assertEqual(abt.treatment_key, "treated_group")
        self.assertEqual(abt.outcome_key, "post_4w_repeat_purchase")
        self.assertEqual(len(abt.rows), len(self.warehouse["customers"]))
        sample = abt.rows[0]
        self.assertIn("pre_order_count", sample)
        self.assertIn("post_4w_repeat_purchase", sample)
        self.assertTrue(any("before treatment_week" in check for check in plan.leakage_checks))

    def test_pre_order_count_uses_only_orders_before_treatment_week(self):
        builder = ABTBuilderAgent()
        plan = builder.plan(self.profile)
        abt = builder.materialize(self.warehouse, plan)
        first_treated = next(row for row in abt.rows if row["treated_group"] == 1)
        customer_orders = [
            row
            for row in self.warehouse["orders"]
            if row["customer_id"] == first_treated["customer_id"]
        ]
        expected_pre = sum(1 for row in customer_orders if row["order_week"] < first_treated["treatment_week"])
        expected_post = sum(
            1
            for row in customer_orders
            if first_treated["treatment_week"] <= row["order_week"] <= first_treated["treatment_week"] + 4
        )
        self.assertEqual(first_treated["pre_order_count"], expected_pre)
        self.assertEqual(first_treated["post_4w_repeat_purchase"], int(expected_post >= 1))


if __name__ == "__main__":
    unittest.main()
