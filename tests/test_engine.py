import unittest

from mind.catalog import SCENARIOS, get_scenario
from mind.engine import run_simulation
from mind.models import Asset, Scenario, SimulationParameters


class ModelValidationTests(unittest.TestCase):
    def test_catalog_scenarios_have_valid_dependency_graphs(self):
        self.assertGreaterEqual(len(SCENARIOS), 3)
        for scenario in SCENARIOS:
            self.assertTrue(scenario.assets)

    def test_cycle_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "cycles"):
            Scenario(
                "cycle_case", "Cycle case", "Test", "A deliberately cyclic test graph.",
                0.5, 10,
                (Asset("node_a", "Node A", "Test", 0.5, 0.5, 0.5, ("node_b",)),
                 Asset("node_b", "Node B", "Test", 0.5, 0.5, 0.5, ("node_a",))),
            )

    def test_unknown_dependency_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unknown dependencies"):
            Scenario(
                "bad_graph", "Bad graph", "Test", "Unknown dependency test.", 0.5, 10,
                (Asset("node_a", "Node A", "Test", 0.5, 0.5, 0.5, ("missing",)),),
            )

    def test_parameters_reject_booleans_and_out_of_range_values(self):
        with self.assertRaisesRegex(ValueError, "response_units must be an integer"):
            SimulationParameters(response_units=True)
        with self.assertRaisesRegex(ValueError, "intensity_multiplier"):
            SimulationParameters(intensity_multiplier=2.0)
        with self.assertRaisesRegex(ValueError, "multiple of 15"):
            SimulationParameters(horizon_minutes=61)


class EngineTests(unittest.TestCase):
    def test_simulation_is_deterministic_and_bounded(self):
        scenario = get_scenario("industrial_fire")
        params = SimulationParameters()
        first = run_simulation(scenario, params)
        second = run_simulation(scenario, params)
        self.assertEqual(first, second)
        self.assertGreaterEqual(first["summary"]["peak_risk_score"], 0)
        self.assertLessEqual(first["summary"]["peak_risk_score"], 100)
        self.assertEqual(len(first["timeline"]), 17)
        self.assertEqual(first["summary"]["asset_count"], len(scenario.assets))

    def test_longer_response_delay_does_not_improve_peak_risk(self):
        scenario = get_scenario("utility_outage")
        early = run_simulation(scenario, SimulationParameters(response_delay_minutes=0))
        late = run_simulation(scenario, SimulationParameters(response_delay_minutes=120))
        self.assertLessEqual(early["summary"]["peak_risk_score"], late["summary"]["peak_risk_score"])

    def test_result_contains_safe_use_notice_and_asset_outcomes(self):
        result = run_simulation(get_scenario("urban_flooding"), SimulationParameters())
        self.assertIn("not a real-world forecast", result["model_notice"])
        self.assertEqual(len(result["asset_results"]), 5)
        self.assertEqual(result["timeline"][0]["minute"], 0)
        self.assertEqual(result["timeline"][-1]["minute"], 240)


if __name__ == "__main__":
    unittest.main()
