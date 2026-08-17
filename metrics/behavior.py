from __future__ import annotations

from metrics.base import MetricCalculator, MetricContext
from simulator.types import SimulationResult


class BehaviorMetrics(MetricCalculator):
    domain = "behavior"

    def calculate(self, result: SimulationResult, context: MetricContext) -> dict[str, float]:
        events = result.events
        deadlocks = [event for event in events if event["type"] == "deadlock"]
        blocked = [event for event in events if event["type"] == "blocked"]
        stops = sum(frame.speed_mps < 0.15 for frame in result.frames)
        obstacle_category = {"blocked_lane", "construction_zone", "deadlock"}
        return {
            "deadlock": float(bool(deadlocks)),
            "blocked_duration": float(deadlocks[0].get("blocked_duration", 0.0) if deadlocks else 0.0),
            "unnecessary_stop": float(stops / max(len(result.frames), 1)) if context.category not in obstacle_category else 0.0,
            "replanning_count": float(len(blocked) + len(deadlocks)),
            "yield_correctness": float(not any(event["type"] == "collision" for event in events)),
        }
