from __future__ import annotations

import math

from metrics.base import MetricCalculator, MetricContext
from simulator.types import SimulationResult


class ProgressMetrics(MetricCalculator):
    domain = "progress"

    def calculate(self, result: SimulationResult, context: MetricContext) -> dict[str, float]:
        frames = result.frames
        completion = float(result.metadata.get("route_completion", 0.0))
        collision = any(event["type"] == "collision" for event in result.events)
        reached_goal = any(event["type"] == "goal_reached" for event in result.events)
        distance = sum(
            math.dist((previous.x, previous.y), (current.x, current.y))
            for previous, current in zip(frames, frames[1:])
        )
        time_to_goal = next((event["timestamp"] for event in result.events if event["type"] == "goal_reached"), None)
        return {
            "route_completion": completion,
            "task_success": float(reached_goal and not collision),
            "time_to_goal": float(time_to_goal if time_to_goal is not None else frames[-1].timestamp if frames else 0.0),
            "delivery_completion": float(reached_goal),
            "distance_traveled": distance,
        }
