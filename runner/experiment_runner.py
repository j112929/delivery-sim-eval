from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

import yaml

from runner.manifest import expand_parameter_sweep, load_scenarios, scenario_manifest
from runner.scheduler import execute_jobs
from runner.worker import RunJob, execute_run
from simulator.types import Experiment, Scenario
from storage.duckdb_store import DuckDBStore
from storage.parquet_store import ParquetStore
from storage.schemas import validate_metric_rows


def _git_sha(root: Path) -> str:
    completed = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, text=True, capture_output=True, check=False)
    return completed.stdout.strip() if completed.returncode == 0 else "unknown"


def _config_hash(config: dict[str, Any]) -> str:
    normalized = json.dumps(config, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]


def load_config(config_dir: Path) -> dict[str, Any]:
    config: dict[str, Any] = {}
    for filename in ("default.yaml", "metrics.yaml", "regression.yaml"):
        path = config_dir / filename
        if path.exists():
            config.update(yaml.safe_load(path.read_text(encoding="utf-8")) or {})
    return config


class ExperimentRunner:
    def __init__(self, project_root: Path, output_dir: Path | None = None):
        self.project_root = project_root
        self.config = load_config(project_root / "configs")
        configured_output = self.config.get("runtime", {}).get("output_dir", "outputs")
        self.output_dir = output_dir or (project_root / configured_output)

    def run(
        self,
        *, baseline: str, candidate: str, scenario_set: str = "core20", seeds: int = 10,
        workers: int | None = None, simulator: str | None = None, sweep: bool = False,
    ) -> tuple[Experiment, Path, list[dict[str, Any]]]:
        if scenario_set != "core20":
            raise ValueError("MVP currently provides the 'core20' scenario set")
        scenarios = load_scenarios(self.project_root / "scenarios")
        if sweep:
            scenarios = [expanded for scenario in scenarios for expanded in expand_parameter_sweep(scenario)]
        seed_values = list(range(seeds))
        created_at = datetime.now(timezone.utc)
        experiment_id = f"exp_{created_at.strftime('%Y%m%d_%H%M%S')}_{hashlib.sha1(f'{baseline}:{candidate}:{created_at.timestamp()}'.encode()).hexdigest()[:6]}"
        experiment = Experiment(
            experiment_id=experiment_id, baseline_version=baseline, candidate_version=candidate,
            scenario_set=scenario_set, seeds=seed_values, created_at=created_at,
            metadata={"simulator": simulator or self.config["runtime"]["simulator"], "sweep": sweep},
        )
        experiment_dir = self.output_dir / experiment_id
        experiment_dir.mkdir(parents=True, exist_ok=False)
        (experiment_dir / "experiment.json").write_text(json.dumps(experiment.to_dict(), indent=2), encoding="utf-8")
        (experiment_dir / "manifest.json").write_text(json.dumps(scenario_manifest(scenarios, seed_values), indent=2), encoding="utf-8")
        active_workers = workers if workers is not None else int(self.config["runtime"]["workers"])
        active_simulator = simulator or str(self.config["runtime"]["simulator"])
        config_hash = _config_hash(self.config)
        jobs = [RunJob(
            experiment_id=experiment_id, version=version, scenario=scenario.to_dict(), seed=seed,
            output_dir=str(self.output_dir), simulator=active_simulator,
            max_steps=int(self.config["runtime"]["max_steps"]), dt_seconds=float(self.config["runtime"]["dt_seconds"]),
            git_sha=_git_sha(self.project_root), config_hash=config_hash, kll_k=int(self.config["kll"]["k"]),
        ) for version in (baseline, candidate) for scenario in scenarios for seed in seed_values]
        started = perf_counter()
        results = execute_jobs(jobs, execute_run, active_workers)
        rows = [row for result in results for row in result.rows]
        validate_metric_rows(rows) if rows else None
        parquet_path = ParquetStore().write_rows(experiment_dir / "metrics.parquet", rows)
        summary = {
            "experiment_id": experiment_id, "planned_runs": len(jobs),
            "completed_runs": sum(result.run["status"] == "completed" for result in results),
            "failed_runs": [asdict(result) for result in results if result.error],
            "metrics_path": str(parquet_path),
            "wall_clock_seconds": perf_counter() - started,
            "simulation_wall_clock_seconds": sum(result.wall_clock_seconds for result in results),
            "throughput_runs_per_second": sum(result.run["status"] == "completed" for result in results) / max(perf_counter() - started, 0.001),
        }
        (experiment_dir / "run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        database = DuckDBStore(self.output_dir / "experiments.duckdb")
        database.save_experiment(experiment_id, experiment.to_dict() | summary)
        database.close()
        return experiment, experiment_dir, summary
