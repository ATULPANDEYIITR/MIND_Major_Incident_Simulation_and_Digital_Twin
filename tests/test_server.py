import csv
import io
import json
import threading
import unittest
from contextlib import redirect_stderr
from http.server import ThreadingHTTPServer
from io import StringIO
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from mind.server import MAX_BODY_BYTES, MindRequestHandler


class ServerIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), MindRequestHandler)
        cls.server.runs = {}
        cls.server.runs_lock = threading.Lock()
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def get_json(self, path):
        with urlopen(self.base_url + path, timeout=3) as response:
            return response.status, response.headers, json.loads(response.read())

    def post(self, payload, content_type="application/json", path="/api/simulations"):
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        request = Request(
            self.base_url + path,
            data=body,
            method="POST",
            headers={"Content-Type": content_type},
        )
        try:
            with urlopen(request, timeout=3) as response:
                return response.status, response.headers, json.loads(response.read())
        except HTTPError as error:
            return error.code, error.headers, json.loads(error.read())

    def test_health_and_security_headers(self):
        status, headers, body = self.get_json("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertIn("default-src 'self'", headers["Content-Security-Policy"])

    def test_dashboard_assets_are_served(self):
        with urlopen(self.base_url + "/", timeout=3) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b"MIND", response.read())

    def test_catalog_endpoint(self):
        status, _, body = self.get_json("/api/scenarios")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(body["scenarios"]), 3)

    def test_create_and_retrieve_simulation(self):
        status, _, body = self.post({"scenario_id": "industrial_fire"})
        self.assertEqual(status, 201)
        run_id = body["run_id"]
        self.assertEqual(len(body["result"]["timeline"]), 17)
        metadata = body["result"]["run_metadata"]
        self.assertEqual(metadata["run_id"], run_id)
        self.assertEqual(len(metadata["input_fingerprint"]), 64)
        self.assertTrue(metadata["deterministic"])
        read_status, _, saved = self.get_json(f"/api/simulations/{run_id}")
        self.assertEqual(read_status, 200)
        self.assertEqual(saved["result"], body["result"])

    def test_input_fingerprint_is_stable_for_equivalent_validated_inputs(self):
        first_status, _, first = self.post({"scenario_id": "industrial_fire"})
        second_status, _, second = self.post({"scenario_id": "industrial_fire"})
        self.assertEqual(first_status, 201)
        self.assertEqual(second_status, 201)
        first_metadata = first["result"]["run_metadata"]
        second_metadata = second["result"]["run_metadata"]
        self.assertNotEqual(first["run_id"], second["run_id"])
        self.assertEqual(first_metadata["input_fingerprint"], second_metadata["input_fingerprint"])

    def test_run_csv_export_contains_metadata_timeline_and_assets(self):
        status, _, body = self.post({"scenario_id": "industrial_fire"})
        self.assertEqual(status, 201)
        run_id = body["run_id"]
        with urlopen(self.base_url + f"/api/simulations/{run_id}/export?format=csv", timeout=3) as response:
            exported = response.read().decode("utf-8")
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers["Content-Type"], "text/csv; charset=utf-8")
            self.assertIn(f'mind-{run_id}.csv', response.headers["Content-Disposition"])
        rows = list(csv.DictReader(io.StringIO(exported)))
        kinds = {row["record_type"] for row in rows}
        self.assertEqual(kinds, {"metadata", "summary", "timeline", "asset"})
        self.assertEqual(sum(row["record_type"] == "timeline" for row in rows), 17)
        metadata = next(row for row in rows if row["record_type"] == "metadata")
        self.assertEqual(metadata["run_id"], run_id)
        self.assertEqual(len(metadata["input_fingerprint"]), 64)

    def test_export_rejects_unsupported_format(self):
        with self.assertRaises(HTTPError) as context:
            urlopen(self.base_url + "/api/simulations/unknown/export?format=json", timeout=3)
        self.assertEqual(context.exception.code, 400)
        payload = json.loads(context.exception.read())
        self.assertEqual(payload["error"]["code"], "unsupported_export_format")

    def test_export_of_unknown_run_is_not_found(self):
        with self.assertRaises(HTTPError) as context:
            urlopen(self.base_url + "/api/simulations/not-a-run/export?format=csv", timeout=3)
        self.assertEqual(context.exception.code, 404)
        payload = json.loads(context.exception.read())
        self.assertEqual(payload["error"]["code"], "not_found")

    def test_comparison_returns_deltas_against_first_variant(self):
        payload = {
            "scenario_id": "industrial_fire",
            "runs": [
                {"label": "Current plan", "response_delay_minutes": 60, "response_units": 3},
                {"label": "Earlier response", "response_delay_minutes": 0, "response_units": 3},
                {"label": "More capacity", "response_delay_minutes": 60, "response_units": 8},
            ],
        }
        status, _, body = self.post(payload, path="/api/simulations/compare")
        self.assertEqual(status, 200)
        self.assertEqual(body["baseline_label"], "Current plan")
        self.assertEqual(len(body["variants"]), 3)
        self.assertEqual(body["variants"][0]["delta_vs_baseline"]["peak_risk_score"], 0.0)
        self.assertLessEqual(
            body["variants"][1]["summary"]["peak_risk_score"],
            body["variants"][0]["summary"]["peak_risk_score"],
        )
        self.assertIn("model outputs", body["model_notice"])

    def test_comparison_rejects_invalid_variant_counts_and_fields(self):
        status, _, body = self.post(
            {"scenario_id": "industrial_fire", "runs": [{"label": "Only one"}]},
            path="/api/simulations/compare",
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], "invalid_comparison")
        status, _, body = self.post(
            {
                "scenario_id": "industrial_fire",
                "runs": [
                    {"label": "Same", "response_units": 2},
                    {"label": "same", "response_units": 3},
                ],
            },
            path="/api/simulations/compare",
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], "duplicate_comparison_label")
        status, _, body = self.post(
            {
                "scenario_id": "industrial_fire",
                "runs": [{"label": "Base"}, {"label": "Invalid", "unknown": 1}],
            },
            path="/api/simulations/compare",
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], "unknown_fields")

    def test_comparison_caps_variant_count_and_rejects_invalid_values(self):
        status, _, body = self.post(
            {"scenario_id": "industrial_fire", "runs": [{"label": str(i)} for i in range(6)]},
            path="/api/simulations/compare",
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], "invalid_comparison")
        status, _, body = self.post(
            {
                "scenario_id": "industrial_fire",
                "runs": [{"label": "Base"}, {"label": "Invalid", "response_units": True}],
            },
            path="/api/simulations/compare",
        )
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], "validation_error")

    def test_validation_unknown_scenario_and_unknown_fields(self):
        status, _, body = self.post({"scenario_id": "not_a_scenario"})
        self.assertEqual(status, 404)
        self.assertEqual(body["error"]["code"], "scenario_not_found")
        status, _, body = self.post({"scenario_id": "industrial_fire", "extra": 1})
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], "unknown_fields")
        status, _, body = self.post({"scenario_id": "industrial_fire", "response_units": True})
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], "validation_error")

    def test_malformed_content_type_and_body_size(self):
        status, _, body = self.post({"scenario_id": "industrial_fire"}, "text/plain")
        self.assertEqual(status, 415)
        status, _, body = self.post(b"{")
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], "invalid_json")
        status, _, body = self.post(b"x" * (MAX_BODY_BYTES + 1))
        self.assertEqual(status, 413)

    def test_unsupported_methods_are_rejected_as_json(self):
        request = Request(self.base_url + "/api/health", method="DELETE")
        with self.assertRaises(HTTPError) as context:
            urlopen(request, timeout=3)
        self.assertEqual(context.exception.code, 405)
        payload = json.loads(context.exception.read())
        self.assertEqual(payload["error"]["code"], "method_not_allowed")

    def test_default_access_log_does_not_emit_client_metadata(self):
        handler = object.__new__(MindRequestHandler)
        stream = StringIO()
        with redirect_stderr(stream):
            handler.log_message("%s", "GET /sensitive-target?q=private")
        self.assertEqual(stream.getvalue(), "")

    def test_unknown_static_path_is_not_served(self):
        with self.assertRaises(HTTPError) as context:
            urlopen(self.base_url + "/../../etc/passwd", timeout=3)
        self.assertEqual(context.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
