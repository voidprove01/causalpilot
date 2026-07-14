"""Shared helpers for optional integration adapters."""

from __future__ import annotations

import importlib.util
from typing import Any

from causal_agent.models import AnalyticalBaseTable


class OptionalIntegrationError(RuntimeError):
    pass


def require_module(module_name: str, install_extra: str) -> None:
    if importlib.util.find_spec(module_name) is None:
        raise OptionalIntegrationError(
            f"Optional dependency {module_name!r} is not installed. "
            f"Install with `pip install -e '.[{install_extra}]'` to use this adapter."
        )


def abt_to_dataframe(abt: AnalyticalBaseTable) -> Any:
    require_module("pandas", "causal")
    import pandas as pd

    return pd.DataFrame(abt.rows)


def numeric_covariates(abt: AnalyticalBaseTable) -> list[str]:
    rows = abt.rows
    keys = []
    for key in abt.covariate_keys:
        if all(isinstance(row.get(key), (int, float)) and not isinstance(row.get(key), bool) for row in rows):
            keys.append(key)
    return keys
