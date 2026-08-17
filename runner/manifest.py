from __future__ import annotations

import itertools
from pathlib import Path
from typing import Any, Iterable

import yaml

from simulator.types import Scenario


REQUIRED_SCENARIO_FIELDS = {"id", "category", "map", "ego"}


def parse_scenario(path: Path) -> Scenario:
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"Scenario {path} must contain a YAML mapping")
    missing = REQUIRED_SCENARIO_FIELDS - payload.keys()
    if missing:
        raise ValueError(f"Scenario {path} is missing: {', '.join(sorted(missing))}")
    ego = payload["ego"]
    if not {"start", "goal"}.issubset(ego):
        raise ValueError(f"Scenario {path} ego must define start and goal")
    return Scenario(
        id=str(payload["id"]), category=str(payload["category"]), map_name=str(payload["map"]),
        ego=ego, actors=list(payload.get("actors", [])), environment=dict(payload.get("environment", {})),
        parameters=dict(payload.get("parameters", {})), tags=list(payload.get("tags", [])), source_path=str(path),
    )


def load_scenarios(scenario_root: Path) -> list[Scenario]:
    scenarios = [parse_scenario(path) for path in sorted(scenario_root.rglob("*.yaml"))]
    if not scenarios:
        raise ValueError(f"No scenario YAML files found in {scenario_root}")
    ids = [scenario.id for scenario in scenarios]
    if len(ids) != len(set(ids)):
        raise ValueError("Scenario IDs must be unique")
    return scenarios


def expand_parameter_sweep(scenario: Scenario) -> list[Scenario]:
    """Return one scenario instance for every declared parameter combination."""
    parameter_values: dict[str, list[Any]] = {}
    for name, config in scenario.parameters.items():
        values = config.get("values", []) if isinstance(config, dict) else []
        parameter_values[name] = list(values) or [None]
    if not parameter_values:
        return [scenario]
    names = list(parameter_values)
    expanded: list[Scenario] = []
    for index, combination in enumerate(itertools.product(*(parameter_values[name] for name in names)), start=1):
        selected = dict(zip(names, combination, strict=True))
        expanded.append(Scenario(
            id=f"{scenario.id}__sweep_{index:03d}", category=scenario.category, map_name=scenario.map_name,
            ego=scenario.ego, actors=scenario.actors, environment=scenario.environment,
            parameters={"selected": selected}, tags=scenario.tags, source_path=scenario.source_path,
        ))
    return expanded


def scenario_manifest(scenarios: Iterable[Scenario], seeds: Iterable[int]) -> list[dict[str, Any]]:
    return [{"scenario_id": scenario.id, "category": scenario.category, "seed": seed}
            for scenario in scenarios for seed in seeds]
