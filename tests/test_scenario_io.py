import json
import tempfile
import unittest
from pathlib import Path

from mind.scenario_io import (
    MAX_SCENARIO_FILE_BYTES,
    ScenarioDocumentError,
    load_scenario_file,
    parse_scenario_document,
)

VALID_DOCUMENT = {
    "schema_version": 1,
    "scenario": {
        "scenario_id": "test_network",
        "name": "Test network",
        "incident_type": "Infrastructure",
        "description": "A small fictional validation scenario.",
        "base_intensity": 0.6,
        "exposed_population": 100,
        "assets": [
            {
                "asset_id": "power",
                "name": "Power supply",
                "category": "Utilities",
                "criticality": 0.9,
                "exposure": 0.8,
                "vulnerability": 0.7,
                "depends_on": [],
            },
            {
                "asset_id": "water",
                "name": "Water service",
                "category": "Utilities",
                "criticality": 0.8,
                "exposure": 0.7,
                "vulnerability": 0.6,
                "depends_on": ["power"],
            },
        ],
    },
}


class ScenarioDocumentTests(unittest.TestCase):
    def test_valid_document_builds_immutable_domain_scenario(self):
        scenario = parse_scenario_document(json.dumps(VALID_DOCUMENT))
        self.assertEqual(scenario.scenario_id, "test_network")
        self.assertEqual(len(scenario.assets), 2)
        self.assertEqual(scenario.assets[1].depends_on, ("power",))

    def test_unknown_fields_are_rejected_at_each_level(self):
        document = json.loads(json.dumps(VALID_DOCUMENT))
        document["unexpected"] = True
        with self.assertRaisesRegex(ScenarioDocumentError, "unsupported fields"):
            parse_scenario_document(json.dumps(document))

        document = json.loads(json.dumps(VALID_DOCUMENT))
        document["scenario"]["assets"][0]["unexpected"] = "value"
        with self.assertRaisesRegex(ScenarioDocumentError, "unsupported fields"):
            parse_scenario_document(json.dumps(document))

    def test_duplicate_keys_and_non_finite_numbers_are_rejected(self):
        duplicate = (
            '{"schema_version":1,"schema_version":1,"scenario":{}}'
        )
        with self.assertRaisesRegex(ScenarioDocumentError, "duplicate JSON key"):
            parse_scenario_document(duplicate)

        non_finite = json.dumps(VALID_DOCUMENT).replace('"base_intensity": 0.6', '"base_intensity": NaN')
        with self.assertRaisesRegex(ScenarioDocumentError, "non-finite"):
            parse_scenario_document(non_finite)

    def test_invalid_schema_version_and_boolean_numbers_are_rejected(self):
        document = json.loads(json.dumps(VALID_DOCUMENT))
        document["schema_version"] = True
        with self.assertRaisesRegex(ScenarioDocumentError, "schema_version"):
            parse_scenario_document(json.dumps(document))

        document["schema_version"] = 1.0
        with self.assertRaisesRegex(ScenarioDocumentError, "schema_version"):
            parse_scenario_document(json.dumps(document))

        document = json.loads(json.dumps(VALID_DOCUMENT))
        document["scenario"]["assets"][0]["criticality"] = True
        with self.assertRaisesRegex(ScenarioDocumentError, "criticality"):
            parse_scenario_document(json.dumps(document))

    def test_missing_dependency_and_cycles_are_rejected(self):
        document = json.loads(json.dumps(VALID_DOCUMENT))
        document["scenario"]["assets"][1]["depends_on"] = ["missing"]
        with self.assertRaisesRegex(ScenarioDocumentError, "unknown dependencies"):
            parse_scenario_document(json.dumps(document))

        document = json.loads(json.dumps(VALID_DOCUMENT))
        document["scenario"]["assets"][0]["depends_on"] = ["water"]
        with self.assertRaisesRegex(ScenarioDocumentError, "cycles"):
            parse_scenario_document(json.dumps(document))

    def test_asset_count_and_dependency_shape_are_bounded(self):
        document = json.loads(json.dumps(VALID_DOCUMENT))
        document["scenario"]["assets"] = []
        with self.assertRaisesRegex(ScenarioDocumentError, "between 1 and 50"):
            parse_scenario_document(json.dumps(document))

        document = json.loads(json.dumps(VALID_DOCUMENT))
        document["scenario"]["assets"][1]["depends_on"] = "power"
        with self.assertRaisesRegex(ScenarioDocumentError, "array of strings"):
            parse_scenario_document(json.dumps(document))

    def test_loader_rejects_oversized_and_non_utf8_files(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "scenario.json"
            path.write_bytes(b"x" * (MAX_SCENARIO_FILE_BYTES + 1))
            with self.assertRaisesRegex(ScenarioDocumentError, "must not exceed"):
                load_scenario_file(path)

            path.write_bytes(b"\xff\xfe")
            with self.assertRaisesRegex(ScenarioDocumentError, "UTF-8"):
                load_scenario_file(path)

    def test_loader_reads_valid_file_and_reports_missing_file(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "scenario.json"
            path.write_text(json.dumps(VALID_DOCUMENT), encoding="utf-8")
            scenario = load_scenario_file(path)
            self.assertEqual(scenario.scenario_id, "test_network")

            with self.assertRaisesRegex(ScenarioDocumentError, "cannot read"):
                load_scenario_file(path.with_name("missing.json"))


if __name__ == "__main__":
    unittest.main()
