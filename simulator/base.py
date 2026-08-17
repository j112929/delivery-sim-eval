from __future__ import annotations

from abc import ABC, abstractmethod

from simulator.types import Scenario, SimulationResult


class SimulatorAdapter(ABC):
    """Normalizes a simulator into frames/events consumed by offline metrics."""

    name = "base"

    @abstractmethod
    def run(self, scenario: Scenario, seed: int, version: str) -> SimulationResult:
        """Execute one deterministic scenario/version/seed case."""

    def close(self) -> None:
        """Release simulator resources when an adapter owns them."""
