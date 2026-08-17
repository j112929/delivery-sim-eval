from __future__ import annotations

import unittest

import numpy as np

from delivery_sim_eval.statistics.bootstrap import paired_bootstrap
from delivery_sim_eval.statistics.kll import KLLSketch
from delivery_sim_eval.statistics.regression import RegressionClass, classify_regression


class StatisticsTests(unittest.TestCase):
    def test_kll_tracks_shifted_normal_quantiles(self) -> None:
        rng = np.random.default_rng(7)
        baseline = rng.normal(20, 3, size=5000)
        candidate = rng.normal(22, 3, size=5000)
        base_sketch, candidate_sketch = KLLSketch(k=200), KLLSketch(k=200)
        base_sketch.extend(baseline)
        candidate_sketch.extend(candidate)
        for probability in (0.50, 0.90, 0.95):
            self.assertGreater(candidate_sketch.quantile(probability), base_sketch.quantile(probability))

    def test_kll_merge_is_close_to_single_sketch(self) -> None:
        values = list(np.random.default_rng(2).normal(size=2000))
        one = KLLSketch(k=200)
        one.extend(values)
        merged = KLLSketch(k=200)
        for start in range(0, len(values), 200):
            worker = KLLSketch(k=200)
            worker.extend(values[start:start + 200])
            merged.merge(worker)
        self.assertLess(abs(one.quantile(0.95) - merged.quantile(0.95)), 0.35)

    def test_bootstrap_detects_known_paired_offset(self) -> None:
        baseline = np.linspace(1, 100, 100)
        result = paired_bootstrap(baseline, baseline + 2, iterations=1000, seed=8)
        self.assertAlmostEqual(result.mean_diff, 2.0, places=6)
        self.assertGreater(result.ci_low, 0.0)

    def test_classifier_requires_both_signals_for_clear_regression(self) -> None:
        bootstrap = paired_bootstrap([1, 2, 3, 4], [3, 4, 5, 6], iterations=500)
        classification = classify_regression({"p50": 2.0, "p90": 2.1, "p95": 2.2, "p99": 2.2}, bootstrap, threshold=0.5)
        self.assertEqual(classification, RegressionClass.BROAD_SHIFT)


if __name__ == "__main__":
    unittest.main()
