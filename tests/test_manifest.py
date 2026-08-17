from __future__ import annotations

from pathlib import Path
import unittest

from runner.manifest import expand_parameter_sweep, load_scenarios


class ScenarioManifestTests(unittest.TestCase):
    def test_core_library_parses_and_has_twenty_scenarios(self) -> None:
        root = Path(__file__).resolve().parents[1]
        scenarios = load_scenarios(root / "scenarios")
        self.assertEqual(len(scenarios), 20)
        self.assertEqual(len({scenario.id for scenario in scenarios}), 20)

    def test_parameter_sweep_expands_cartesian_product(self) -> None:
        root = Path(__file__).resolve().parents[1]
        pedestrian = next(scenario for scenario in load_scenarios(root / "scenarios") if scenario.id == "pedestrian_crossing_001")
        self.assertEqual(len(expand_parameter_sweep(pedestrian)), 12)


if __name__ == "__main__":
    unittest.main()
