from __future__ import annotations

from enum import StrEnum

from delivery_sim_eval.statistics.bootstrap import BootstrapResult


class RegressionClass(StrEnum):
    CLEAR_REGRESSION = "CLEAR_REGRESSION"
    CLEAR_IMPROVEMENT = "CLEAR_IMPROVEMENT"
    TAIL_SHIFT = "TAIL_SHIFT"
    BROAD_SHIFT = "BROAD_SHIFT"
    MIXED = "MIXED"
    NOISY = "NOISY"


def classify_regression(
    quantile_diffs: dict[str, float],
    bootstrap: BootstrapResult,
    *,
    threshold: float,
    worse_is_higher: bool = True,
) -> RegressionClass:
    """Keep KLL distribution shift and paired bootstrap as visible, separate signals."""
    sign = 1.0 if worse_is_higher else -1.0
    directional = {name: value * sign for name, value in quantile_diffs.items()}
    values = list(directional.values())
    has_worse = any(value > threshold for value in values)
    has_better = any(value < -threshold for value in values)
    mixed = has_worse and has_better
    ci_regression = bootstrap.ci_low * sign > 0.0
    ci_improvement = bootstrap.ci_high * sign < 0.0
    broad = all(directional.get(key, 0.0) > threshold for key in ("p50", "p90", "p95"))
    if mixed:
        return RegressionClass.MIXED
    if broad and ci_regression:
        return RegressionClass.BROAD_SHIFT
    if has_worse and ci_regression:
        return RegressionClass.CLEAR_REGRESSION
    if has_better and ci_improvement:
        return RegressionClass.CLEAR_IMPROVEMENT
    if has_worse:
        return RegressionClass.TAIL_SHIFT
    return RegressionClass.NOISY
