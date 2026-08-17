from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Sequence

import numpy as np


@dataclass(frozen=True, slots=True)
class BootstrapResult:
    mean_diff: float
    median_diff: float
    ci_low: float
    ci_high: float
    probability_regression: float
    iterations: int
    confidence_level: float
    paired_count: int

    def to_dict(self) -> dict[str, float | int]:
        return asdict(self)


def paired_bootstrap(
    baseline: Sequence[float],
    candidate: Sequence[float],
    *,
    iterations: int = 2000,
    confidence_level: float = 0.95,
    seed: int = 42,
    worse_is_higher: bool = True,
) -> BootstrapResult:
    """Bootstrap mean paired effect, independently of distribution quantiles."""
    base = np.asarray(baseline, dtype=float)
    cand = np.asarray(candidate, dtype=float)
    if base.shape != cand.shape:
        raise ValueError("Paired bootstrap requires equal-length baseline and candidate values")
    if base.size == 0:
        return BootstrapResult(0.0, 0.0, 0.0, 0.0, 0.0, iterations, confidence_level, 0)
    differences = cand - base
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, base.size, size=(iterations, base.size))
    estimates = differences[indices].mean(axis=1)
    alpha = (1.0 - confidence_level) / 2.0
    sign = 1.0 if worse_is_higher else -1.0
    return BootstrapResult(
        mean_diff=float(differences.mean()),
        median_diff=float(np.median(differences)),
        ci_low=float(np.quantile(estimates, alpha)),
        ci_high=float(np.quantile(estimates, 1.0 - alpha)),
        probability_regression=float(np.mean(estimates * sign > 0.0)),
        iterations=iterations,
        confidence_level=confidence_level,
        paired_count=int(base.size),
    )
