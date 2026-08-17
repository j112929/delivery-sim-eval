from __future__ import annotations

import json
import traceback
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from metrics.base import MetricContext
from metrics.registry import MetricRegistry
from simulator.carla_adapter import CarlaAdapter, SyntheticDeliveryAdapter
from simulator.recorder import ReplayRecorder
from simulator.types import Scenario, SimulationRun
from delivery_sim_eval.statistics.kll import KLLSketch
from storage.parquet_store import ParquetStore
from storage.schemas import metric_row


@dataclass(frozen=True, slots=True)
class RunJob:
    experiment_id: str
    version: str
    scenario: dict
    seed: int
    output_dir: str
    simulator: str
    max_steps: int
    dt_seconds: float
    git_sha: str
    config_hash: str
    kll_k: int


@dataclass(slots=True)
class WorkerResult:
    run: dict
    rows: list[dict]
    wall_clock_seconds: float
    error: str | None = None


def _adapter(job: RunJob):
    if job.simulator == "synthetic":
        return SyntheticDeliveryAdapter(max_steps=job.max_steps, dt_seconds=job.dt_seconds)
    if job.simulator == "carla":
        return CarlaAdapter()
    raise ValueError(f"Unknown simulator adapter: {job.simulator}")


def execute_run(job: RunJob) -> WorkerResult:
    """Process-safe worker: it emits only independent rows and replay artifacts."""
    scenario = Scenario(
        id=job.scenario["id"], category=job.scenario["category"], map_name=job.scenario["map"],
        ego=job.scenario["ego"], actors=job.scenario["actors"], environment=job.scenario["environment"],
        parameters=job.scenario["parameters"], tags=job.scenario["tags"],
    )
    run = SimulationRun(
        run_id=uuid4().hex[:12], experiment_id=job.experiment_id, version=job.version,
        scenario_id=scenario.id, seed=job.seed, status="running", git_sha=job.git_sha,
        config_hash=job.config_hash, category=scenario.category,
    )
    output_path = Path(job.output_dir) / job.experiment_id / "runs" / run.run_id
    try:
        adapter = _adapter(job)
        result = adapter.run(scenario, job.seed, job.version)
        metrics = MetricRegistry()
        values = metrics.calculate_all(result, MetricContext(scenario.id, scenario.category, job.version, job.seed))
        run.status = "completed"
        run.finished_at = datetime.now(timezone.utc)
        recorder = ReplayRecorder(ParquetStore())
        recorder.write(output_path, result, scenario.to_dict(), run.to_dict(), values)
        raw_planner_sketch = KLLSketch(k=job.kll_k)
        raw_planner_sketch.extend(frame.planner_latency_ms for frame in result.frames)
        (output_path / "kll_sketch.bin").write_bytes(raw_planner_sketch.to_bytes())
        rows = [metric_row(
            experiment_id=job.experiment_id, run_id=run.run_id, version=job.version,
            scenario_id=scenario.id, category=scenario.category, seed=job.seed,
            metric_name=name, domain=metrics.domain_for(name), value=value,
        ) for name, value in values.items()]
        return WorkerResult(run=run.to_dict(), rows=rows, wall_clock_seconds=float(result.metadata["wall_clock_seconds"]))
    except Exception as exc:
        run.status = "failed"
        run.finished_at = datetime.now(timezone.utc)
        output_path.mkdir(parents=True, exist_ok=True)
        error = f"{type(exc).__name__}: {exc}"
        (output_path / "run_metadata.json").write_text(json.dumps(run.to_dict() | {"error": error, "traceback": traceback.format_exc()}, indent=2), encoding="utf-8")
        return WorkerResult(run=run.to_dict(), rows=[], wall_clock_seconds=0.0, error=error)
