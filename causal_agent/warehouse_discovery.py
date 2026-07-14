"""Warehouse discovery agent for multi-table causal data preparation."""

from __future__ import annotations

from statistics import mean
from typing import Any

from .models import ColumnProfile, JoinPath, TableProfile, WarehouseProfile
from .warehouse import Warehouse


class WarehouseDiscoveryAgent:
    def profile(self, warehouse: Warehouse) -> WarehouseProfile:
        table_profiles = [self._profile_table(name, rows) for name, rows in warehouse.items()]
        join_paths = self._infer_join_paths(warehouse)
        return WarehouseProfile(
            tables=table_profiles,
            join_paths=join_paths,
            notes=[
                "Profiled local ecommerce warehouse tables.",
                "Inferred join paths from shared key names and table grains.",
            ],
        )

    def _profile_table(self, name: str, rows: list[dict[str, Any]]) -> TableProfile:
        fields = list(rows[0].keys()) if rows else []
        columns = [self._profile_column(field, rows) for field in fields]
        return TableProfile(
            name=name,
            row_count=len(rows),
            grain=self._infer_grain(name, fields),
            primary_key_candidates=[
                field
                for field in fields
                if field.endswith("_id") and _distinct_count(rows, field) == len(rows)
            ],
            foreign_key_candidates=[
                field
                for field in fields
                if field.endswith("_id") and _distinct_count(rows, field) < len(rows)
            ],
            time_fields=[field for field in fields if "week" in field or "date" in field or "timestamp" in field],
            treatment_candidates=[
                field
                for field in fields
                if any(token in field for token in ["eligible", "treatment", "variant", "campaign"])
            ],
            outcome_candidates=[
                field
                for field in fields
                if any(token in field for token in ["order", "purchase", "conversion", "activated", "gmv"])
            ],
            covariate_candidates=[
                field
                for field in fields
                if field not in {"order_id", "event_id", "eligibility_id"}
                and not any(token in field for token in ["eligible", "order_week", "event_week"])
                and not field.endswith("_id")
            ],
            columns=columns,
        )

    def _profile_column(self, field: str, rows: list[dict[str, Any]]) -> ColumnProfile:
        values = [row.get(field) for row in rows]
        non_missing = [value for value in values if value not in {None, ""}]
        return ColumnProfile(
            name=field,
            semantic_role=_semantic_role(field),
            data_type=_infer_type(non_missing),
            missingness=1 - len(non_missing) / len(rows) if rows else 0,
            distinct_count=len(set(non_missing)),
            examples=list(dict.fromkeys(non_missing[:5])),
        )

    def _infer_grain(self, table_name: str, fields: list[str]) -> str:
        if "orders" in table_name or "order_id" in fields:
            return "order-level event table"
        if "marketing_events" in table_name or "event_id" in fields:
            return "customer-event table"
        if "discount_eligibility" in table_name:
            return "customer-campaign eligibility table"
        if "customers" in table_name:
            return "customer dimension"
        if "merchants" in table_name:
            return "merchant dimension"
        return "unknown"

    def _infer_join_paths(self, warehouse: Warehouse) -> list[JoinPath]:
        paths = []
        table_fields = {name: set(rows[0].keys()) for name, rows in warehouse.items() if rows}
        for left, left_fields in table_fields.items():
            for right, right_fields in table_fields.items():
                if left >= right:
                    continue
                shared_keys = sorted(field for field in left_fields & right_fields if field.endswith("_id"))
                for key in shared_keys:
                    paths.append(
                        JoinPath(
                            left_table=left,
                            left_key=key,
                            right_table=right,
                            right_key=key,
                            relationship=self._relationship(warehouse[left], warehouse[right], key),
                        )
                    )
        return paths

    def _relationship(self, left_rows: list[dict[str, Any]], right_rows: list[dict[str, Any]], key: str) -> str:
        left_unique = _distinct_count(left_rows, key) == len(left_rows)
        right_unique = _distinct_count(right_rows, key) == len(right_rows)
        if left_unique and right_unique:
            return "one-to-one"
        if left_unique:
            return "one-to-many"
        if right_unique:
            return "many-to-one"
        return "many-to-many"


def _distinct_count(rows: list[dict[str, Any]], field: str) -> int:
    return len({row.get(field) for row in rows})


def _semantic_role(field: str) -> str:
    if field.endswith("_id"):
        return "identifier"
    if "week" in field or "date" in field or "timestamp" in field:
        return "time"
    if any(token in field for token in ["eligible", "variant", "treatment"]):
        return "treatment"
    if any(token in field for token in ["order", "purchase", "conversion", "gmv", "activated"]):
        return "outcome_or_event"
    return "covariate"


def _infer_type(values: list[Any]) -> str:
    if not values:
        return "unknown"
    if all(isinstance(value, bool) for value in values):
        return "boolean"
    if all(isinstance(value, int) for value in values):
        return "integer"
    if all(isinstance(value, (int, float)) for value in values):
        return "numeric"
    unique_ratio = len(set(values)) / len(values)
    return "categorical" if unique_ratio < 0.3 else "string"
