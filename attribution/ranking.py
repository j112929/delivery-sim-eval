from __future__ import annotations

from dataclasses import asdict, dataclass
from math import sqrt
from typing import Iterable

from delivery_sim_eval.statistics.paired_diff import PairedValue


@dataclass(frozen=True, slots=True)
class AttributionItem:
    level: str
    key: str
    metric_diff: float
    frequency: int
    statistical_confidence: float
    impact_score: float

    def to_dict(self) -> dict[str, float | int | str]:
        return asdict(self)


def rank_clusters(clusters: dict[str, list[PairedValue]], *, level: str, worse_is_higher: bool) -> list[AttributionItem]:
    sign = 1.0 if worse_is_higher else -1.0
    ranked: list[AttributionItem] = []
    for key, pairs in clusters.items():
        diffs = [pair.diff for pair in pairs]
        observed = sum(diffs) / len(diffs)
        if len(diffs) < 2:
            confidence = 0.5
        else:
            mean_diff = observed
            standard_deviation = sqrt(sum((value - mean_diff) ** 2 for value in diffs) / len(diffs))
            standard_error = standard_deviation / sqrt(len(diffs))
            confidence = min(1.0, abs(observed) / max(standard_error * 2.0, 1e-9))
        # Rank harmful changes first, but retain the signed value for inspection.
        impact = max(0.0, observed * sign) * len(pairs) * confidence
        ranked.append(AttributionItem(level, key, observed, len(pairs), confidence, impact))
    return sorted(ranked, key=lambda item: item.impact_score, reverse=True)
