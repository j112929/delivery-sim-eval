from __future__ import annotations

import math

from metrics.base import MetricCalculator, MetricContext
from simulator.types import SimulationResult


def percentile(values: list[float], probability: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = (len(ordered) - 1) * probability
    lo, hi = math.floor(index), math.ceil(index)
    return ordered[lo] if lo == hi else ordered[lo] + (ordered[hi] - ordered[lo]) * (index - lo)


class SafetyMetrics(MetricCalculator):
    domain = "safety"

    def calculate(self, result: SimulationResult, context: MetricContext) -> dict[str, float]:
        frames = result.frames
        collisions = sum(event["type"] == "collision" for event in result.events)
        ttcs = [frame.ttc_seconds for frame in frames]
        distances = [frame.nearest_actor_distance_m for frame in frames]
        hard_brakes = sum(event["type"] == "hard_brake" for event in result.events)
        near_misses = sum(ttc < 1.5 for ttc in ttcs)
        return {
            "collision_count": float(collisions),
            "collision_rate": float(collisions > 0),
            "min_ttc": min(ttcs, default=0.0),
            "ttc_p05": percentile(ttcs, 0.05),
            "min_actor_distance": min(distances, default=0.0),
            "near_miss_count": float(near_misses),
            "hard_brake_count": float(hard_brakes),
        }
