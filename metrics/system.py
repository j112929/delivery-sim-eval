from __future__ import annotations

from metrics.base import MetricCalculator, MetricContext
from metrics.safety import percentile
from simulator.types import SimulationResult


class SystemMetrics(MetricCalculator):
    domain = "system"

    def calculate(self, result: SimulationResult, context: MetricContext) -> dict[str, float]:
        frames = result.frames
        planner = [frame.planner_latency_ms for frame in frames]
        perception = [frame.perception_latency_ms for frame in frames]
        control = [frame.control_latency_ms for frame in frames]
        return {
            "planner_latency": percentile(planner, 0.95),
            "perception_latency": percentile(perception, 0.95),
            "control_latency": percentile(control, 0.95),
            "end_to_end_latency": percentile([a + b + c for a, b, c in zip(planner, perception, control)], 0.95),
            "cpu_utilization": sum(frame.cpu_utilization for frame in frames) / max(len(frames), 1),
            "gpu_utilization": sum(frame.gpu_utilization for frame in frames) / max(len(frames), 1),
            "memory_usage": max((frame.memory_usage_mb for frame in frames), default=0.0),
            "dropped_frame_rate": sum(frame.dropped_frame for frame in frames) / max(len(frames), 1),
        }
