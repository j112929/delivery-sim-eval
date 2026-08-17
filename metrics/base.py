from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from simulator.types import SimulationResult


@dataclass(frozen=True, slots=True)
class MetricContext:
    scenario_id: str
    category: str
    version: str
    seed: int


class MetricCalculator(ABC):
    domain: str

    @abstractmethod
    def calculate(self, result: SimulationResult, context: MetricContext) -> dict[str, float]:
        """Return scalar, per-run values; raw frame streams stay in replay artifacts."""
