import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path



SCENARIO_TEXT = json.dumps({
    "schema_version": 1,
    "scenario": {
        "scenario_id": "cli_network",
        "name": "CLI network",
        "incident_type": "Infrastructure",
        "description": "Fictional CLI integration scenario.",
        "base_intensity": 0.55,
        "exposed_population": 50,
        "assets": [
            {
                "asset_id": "node_a",
                "name": "Node A",
                "category": "Utilities",
                "criticality": 0.8,
                "exposure": 0.7,
                "vulnerability": 0.6,
            }
        ],
    },
})


class CustomScenarioCliTests(unittest.TestCase):
    def test_validate_scenario_command_emits_normalized_document(self):
        from mind.cli import main
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "scenario.json"
            path.write_text(SCENARIO_TEXT, encoding="utf-8")
            output = StringIO()
            with redirect_stdout(output):
                exit_code = main(["validate-scenario", str(path)])
        self.assertEqual(exit_code, 0)
        response = json.loads(output.getvalue())
        self.assertTrue(response["valid"])
        self.assertEqual(response["scenario"]["scenario_id"], "cli_network")

    def test_simulate_command_runs_custom_scenario_file(self):
        from mind.cli import main
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "scenario.json"
            path.write_text(SCENARIO_TEXT, encoding="utf-8")
            output = StringIO()
            with redirect_stdout(output):
                exit_code = main([
                    "simulate",
                    "--scenario-file",
                    str(path),
                    "--horizon",
                    "60",
                ])
        self.assertEqual(exit_code, 0)
        response = json.loads(output.getvalue())
        self.assertEqual(response["scenario_id"], "cli_network")
        self.assertEqual(response["summary"]["horizon_minutes"], 60)

    def test_analyze_command_accepts_custom_scenario_file(self):
        from mind.cli import main
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "scenario.json"
            path.write_text(SCENARIO_TEXT, encoding="utf-8")
            output = StringIO()
            with redirect_stdout(output):
                exit_code = main(["analyze", "--scenario-file", str(path)])
        self.assertEqual(exit_code, 0)
        response = json.loads(output.getvalue())
        self.assertEqual(response["scenario_id"], "cli_network")
        self.assertEqual(response["summary"]["node_count"], 1)


if __name__ == "__main__":
    unittest.main()
