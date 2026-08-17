from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(slots=True)
class Experiment:
    experiment_id: str
    baseline_version: str
    candidate_version: str
    scenario_set: str
    seeds: list[int]
    created_at: datetime
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["created_at"] = self.created_at.isoformat()
        return payload


@dataclass(slots=True)
class SimulationRun:
    run_id: str
    experiment_id: str
    version: str
    scenario_id: str
    seed: int
    status: str
    git_sha: str
    config_hash: str
    category: str = ""
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    finished_at: datetime | None = None

    @property
    def pairing_key(self) -> tuple[str, int]:
        return (self.scenario_id, self.seed)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["started_at"] = self.started_at.isoformat()
        payload["finished_at"] = self.finished_at.isoformat() if self.finished_at else None
        return payload


@dataclass(slots=True)
class Scenario:
    id: str
    category: str
    map_name: str
    ego: dict[str, Any]
    actors: list[dict[str, Any]]
    environment: dict[str, Any]
    parameters: dict[str, Any]
    tags: list[str]
    source_path: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "category": self.category,
            "map": self.map_name,
            "ego": self.ego,
            "actors": self.actors,
            "environment": self.environment,
            "parameters": self.parameters,
            "tags": self.tags,
        }


@dataclass(slots=True)
class Artifact:
    artifact_type: str
    path: str
    run_id: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class Metric:
    name: str
    value: float
    domain: str
    unit: str = ""


@dataclass(slots=True)
class MetricDistribution:
    metric_name: str
    count: int
    min_value: float
    max_value: float
    mean: float
    quantiles: dict[str, float]
    sketch: str | None = None


@dataclass(slots=True)
class RegressionResult:
    metric_name: str
    classification: str
    baseline: MetricDistribution
    candidate: MetricDistribution
    kll_quantile_diffs: dict[str, float]
    bootstrap: dict[str, float]
    threshold: float
    worse_is_higher: bool


@dataclass(slots=True)
class SimulationFrame:
    timestamp: float
    x: float
    y: float
    speed_mps: float
    acceleration_mps2: float
    yaw: float
    nearest_actor_distance_m: float
    ttc_seconds: float
    planner_latency_ms: float
    perception_latency_ms: float
    control_latency_ms: float
    cpu_utilization: float
    gpu_utilization: float
    memory_usage_mb: float
    dropped_frame: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class SimulationResult:
    frames: list[SimulationFrame]
    events: list[dict[str, Any]]
    metadata: dict[str, Any]
