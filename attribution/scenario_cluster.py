from __future__ import annotations

from collections import defaultdict
from typing import Iterable

from delivery_sim_eval.statistics.paired_diff import PairedValue


def cluster_by_category(pairs: Iterable[PairedValue]) -> dict[str, list[PairedValue]]:
    clusters: dict[str, list[PairedValue]] = defaultdict(list)
    for pair in pairs:
        clusters[pair.category].append(pair)
    return dict(clusters)


def cluster_by_scenario(pairs: Iterable[PairedValue]) -> dict[str, list[PairedValue]]:
    clusters: dict[str, list[PairedValue]] = defaultdict(list)
    for pair in pairs:
        clusters[pair.scenario_id].append(pair)
    return dict(clusters)
