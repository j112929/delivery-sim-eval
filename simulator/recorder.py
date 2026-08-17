from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from simulator.types import SimulationResult
from storage.parquet_store import ParquetStore


class ReplayRecorder:
    """Writes self-contained artifacts needed to reproduce and inspect a run."""

    def __init__(self, parquet_store: ParquetStore):
        self.parquet_store = parquet_store

    def write(
        self,
        run_dir: Path,
        result: SimulationResult,
        scenario: dict[str, Any],
        run_metadata: dict[str, Any],
        metric_values: dict[str, float],
    ) -> list[Path]:
        run_dir.mkdir(parents=True, exist_ok=True)
        paths = [self.parquet_store.write_rows(run_dir / "trajectory.parquet", [frame.to_dict() for frame in result.frames])]
        for filename, payload in (
            ("events.json", result.events),
            ("metrics.json", metric_values),
            ("run_metadata.json", run_metadata | {"environment": result.metadata}),
        ):
            path = run_dir / filename
            path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
            paths.append(path)
        scenario_path = run_dir / "scenario.yaml"
        scenario_path.write_text(yaml.safe_dump(scenario, sort_keys=False), encoding="utf-8")
        paths.append(scenario_path)
        return paths
