from __future__ import annotations

import unittest

from attribution.regression_attribution import attribute_regression
from delivery_sim_eval.statistics.paired_diff import pair_metric_rows
from storage.schemas import metric_row, validate_metric_rows


class PairingAttributionStorageTests(unittest.TestCase):
    def _row(self, version: str, scenario: str, seed: int, value: float, category: str = "blocked_lane") -> dict:
        return metric_row(experiment_id="exp", run_id=f"{version}-{scenario}-{seed}", version=version, scenario_id=scenario,
                          category=category, seed=seed, metric_name="planner_latency", domain="system", value=value)

    def test_pairs_only_matching_scenario_and_seed(self) -> None:
        rows = [self._row("baseline", "a", 1, 10), self._row("candidate", "a", 1, 12), self._row("baseline", "b", 2, 10)]
        pairs = pair_metric_rows(rows, "planner_latency", "baseline", "candidate")
        self.assertEqual(len(pairs), 1)
        self.assertEqual(pairs[0].diff, 2)

    def test_attribution_ranks_harmful_scenario(self) -> None:
        rows = [self._row("baseline", "bad", seed, 10, "blocked_lane") for seed in range(3)]
        rows += [self._row("candidate", "bad", seed, 18, "blocked_lane") for seed in range(3)]
        rows += [self._row("baseline", "fine", seed, 10, "pedestrian") for seed in range(3)]
        rows += [self._row("candidate", "fine", seed, 10.2, "pedestrian") for seed in range(3)]
        attribution = attribute_regression(pair_metric_rows(rows, "planner_latency", "baseline", "candidate"), worse_is_higher=True)
        self.assertEqual(attribution["scenarios"][0]["key"], "bad")

    def test_metric_schema_rejects_missing_columns(self) -> None:
        with self.assertRaises(ValueError):
            validate_metric_rows([{"metric_name": "broken"}])


if __name__ == "__main__":
    unittest.main()
