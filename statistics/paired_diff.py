from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True, slots=True)
class PairedValue:
    scenario_id: str
    seed: int
    category: str
    baseline: float
    candidate: float

    @property
    def diff(self) -> float:
        return self.candidate - self.baseline


def pair_metric_rows(rows: Iterable[dict[str, object]], metric_name: str, baseline_version: str, candidate_version: str) -> list[PairedValue]:
    """Match strictly by (scenario_id, seed), never by execution order."""
    values: dict[tuple[str, int], dict[str, dict[str, object]]] = {}
    for row in rows:
        if row.get("metric_name") != metric_name or row.get("version") not in {baseline_version, candidate_version}:
            continue
        key = (str(row["scenario_id"]), int(row["seed"]))
        values.setdefault(key, {})[str(row["version"])] = row
    paired: list[PairedValue] = []
    for (scenario_id, seed), by_version in values.items():
        if baseline_version in by_version and candidate_version in by_version:
            base, candidate = by_version[baseline_version], by_version[candidate_version]
            paired.append(PairedValue(scenario_id, seed, str(candidate.get("category", "unknown")),
                                      float(base["value"]), float(candidate["value"])))
    return sorted(paired, key=lambda item: (item.scenario_id, item.seed))
