from __future__ import annotations

import base64
import json
import math
import random
from dataclasses import dataclass, field
from typing import Iterable


@dataclass
class KLLSketch:
    """Compact, mergeable KLL-style quantile sketch.

    Each level has weight ``2**level``. Compaction retains alternating sorted
    samples, keeping the memory footprint bounded while allowing worker sketches
    to be merged without raw latency samples.
    """

    k: int = 200
    seed: int = 42
    levels: list[list[float]] = field(default_factory=lambda: [[]])
    count: int = 0
    min_value: float = math.inf
    max_value: float = -math.inf
    total: float = 0.0
    _compactions: list[int] = field(default_factory=lambda: [0])

    def update(self, value: float) -> None:
        if not math.isfinite(value):
            return
        self.levels[0].append(float(value))
        self.count += 1
        self.total += value
        self.min_value = min(self.min_value, value)
        self.max_value = max(self.max_value, value)
        self._compact_from(0)

    def extend(self, values: Iterable[float]) -> None:
        for value in values:
            self.update(float(value))

    def _ensure_level(self, level: int) -> None:
        while len(self.levels) <= level:
            self.levels.append([])
            self._compactions.append(0)

    def _compact_from(self, level: int) -> None:
        current = level
        while current < len(self.levels) and len(self.levels[current]) > self.k:
            values = sorted(self.levels[current])
            # Compact an even number of items so their represented weight is
            # preserved exactly. An odd unpaired item remains at this level.
            compactable = values[:-1] if len(values) % 2 else values
            self.levels[current] = values[-1:] if len(values) % 2 else []
            self._ensure_level(current + 1)
            # Alternating parity removes deterministic directional bias while
            # preserving reproducibility across a worker's update order.
            parity = (self.seed + current + self._compactions[current]) % 2
            self._compactions[current] += 1
            self.levels[current + 1].extend(compactable[parity::2])
            current += 1

    def merge(self, other: "KLLSketch") -> "KLLSketch":
        if self.k != other.k:
            raise ValueError("Cannot merge KLL sketches with different k values")
        if other.count == 0:
            return self
        self.count += other.count
        self.total += other.total
        self.min_value = min(self.min_value, other.min_value)
        self.max_value = max(self.max_value, other.max_value)
        for level, values in enumerate(other.levels):
            self._ensure_level(level)
            self.levels[level].extend(values)
            self._compact_from(level)
        return self

    @property
    def mean(self) -> float:
        return self.total / self.count if self.count else 0.0

    def quantile(self, probability: float) -> float:
        if not 0.0 <= probability <= 1.0:
            raise ValueError("Quantile probability must be within [0, 1]")
        if self.count == 0:
            return 0.0
        weighted = sorted((value, 1 << level) for level, values in enumerate(self.levels) for value in values)
        target = probability * (self.count - 1)
        cumulative = 0
        for value, weight in weighted:
            cumulative += weight
            if cumulative > target:
                return value
        return weighted[-1][0]

    def quantiles(self, probabilities: Iterable[float] = (0.50, 0.90, 0.95, 0.99)) -> dict[str, float]:
        return {f"p{int(probability * 100):02d}": self.quantile(probability) for probability in probabilities}

    def to_bytes(self) -> bytes:
        payload = {"k": self.k, "seed": self.seed, "levels": self.levels, "count": self.count,
                   "min_value": self.min_value, "max_value": self.max_value, "total": self.total,
                   "compactions": self._compactions}
        return json.dumps(payload, separators=(",", ":")).encode("utf-8")

    @classmethod
    def from_bytes(cls, data: bytes) -> "KLLSketch":
        payload = json.loads(data.decode("utf-8"))
        return cls(k=payload["k"], seed=payload["seed"], levels=payload["levels"], count=payload["count"],
                   min_value=payload["min_value"], max_value=payload["max_value"], total=payload["total"],
                   _compactions=payload["compactions"])

    def to_base64(self) -> str:
        return base64.b64encode(self.to_bytes()).decode("ascii")

    @classmethod
    def from_base64(cls, value: str) -> "KLLSketch":
        return cls.from_bytes(base64.b64decode(value.encode("ascii")))
