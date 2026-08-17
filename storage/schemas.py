from __future__ import annotations

from typing import Any


METRIC_COLUMNS = (
    "experiment_id", "run_id", "version", "scenario_id", "category", "seed",
    "metric_name", "domain", "value", "unit", "status",
)


def metric_row(
    *, experiment_id: str, run_id: str, version: str, scenario_id: str, category: str,
    seed: int, metric_name: str, domain: str, value: float, unit: str = "", status: str = "completed",
) -> dict[str, Any]:
    return {
        "experiment_id": experiment_id, "run_id": run_id, "version": version,
        "scenario_id": scenario_id, "category": category, "seed": int(seed),
        "metric_name": metric_name, "domain": domain, "value": float(value),
        "unit": unit, "status": status,
    }


def validate_metric_rows(rows: list[dict[str, Any]]) -> None:
    missing = [column for row in rows for column in METRIC_COLUMNS if column not in row]
    if missing:
        raise ValueError(f"Metric rows are missing required columns: {sorted(set(missing))}")
