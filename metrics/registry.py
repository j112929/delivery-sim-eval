from __future__ import annotations

from metrics.base import MetricContext
from metrics.behavior import BehaviorMetrics
from metrics.comfort import ComfortMetrics
from metrics.progress import ProgressMetrics
from metrics.safety import SafetyMetrics
from metrics.system import SystemMetrics
from simulator.types import SimulationResult


class MetricRegistry:
    """Central metric registry; additions never need simulator-specific code."""

    def __init__(self) -> None:
        self.calculators = [SafetyMetrics(), ProgressMetrics(), BehaviorMetrics(), ComfortMetrics(), SystemMetrics()]

    def calculate_all(self, result: SimulationResult, context: MetricContext) -> dict[str, float]:
        values: dict[str, float] = {}
        for calculator in self.calculators:
            values.update(calculator.calculate(result, context))
        return values

    def domain_for(self, metric_name: str) -> str:
        for calculator in self.calculators:
            # Metric calculation is intentionally cheap in the synthetic case;
            # the static domain map below avoids coupling registry to runtime data.
            if metric_name in _DOMAIN_METRICS[calculator.domain]:
                return calculator.domain
        return "unknown"


_DOMAIN_METRICS = {
    "safety": {"collision_count", "collision_rate", "min_ttc", "ttc_p05", "min_actor_distance", "near_miss_count", "hard_brake_count"},
    "progress": {"route_completion", "task_success", "time_to_goal", "delivery_completion", "distance_traveled"},
    "behavior": {"deadlock", "blocked_duration", "unnecessary_stop", "replanning_count", "yield_correctness"},
    "comfort": {"max_acceleration", "max_deceleration", "jerk_p95", "lateral_acceleration"},
    "system": {"planner_latency", "perception_latency", "control_latency", "end_to_end_latency", "cpu_utilization", "gpu_utilization", "memory_usage", "dropped_frame_rate"},
}
