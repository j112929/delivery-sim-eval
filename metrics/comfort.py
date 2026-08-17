from __future__ import annotations

from metrics.base import MetricCalculator, MetricContext
from metrics.safety import percentile
from simulator.types import SimulationResult


class ComfortMetrics(MetricCalculator):
    domain = "comfort"

    def calculate(self, result: SimulationResult, context: MetricContext) -> dict[str, float]:
        frames = result.frames
        accelerations = [frame.acceleration_mps2 for frame in frames]
        jerks = [abs((current.acceleration_mps2 - previous.acceleration_mps2) / max(current.timestamp - previous.timestamp, 0.001))
                 for previous, current in zip(frames, frames[1:])]
        lateral = [abs(frame.speed_mps ** 2 * 0.02) for frame in frames]
        return {
            "max_acceleration": max(accelerations, default=0.0),
            "max_deceleration": abs(min(accelerations, default=0.0)),
            "jerk_p95": percentile(jerks, 0.95),
            "lateral_acceleration": max(lateral, default=0.0),
        }
