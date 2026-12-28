import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, urlopen

from mind.server import MindHTTPServer, MindRequestHandler
from mind.storage import SQLiteRunStore


class PersistentRunHistoryIntegrationTests(unittest.TestCase):
    def test_run_can_be_retrieved_after_server_restart(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Path(temporary_directory) / "mind-runs.sqlite3"
            first_store = SQLiteRunStore(database)
            first_server = MindHTTPServer(
                ("127.0.0.1", 0),
                MindRequestHandler,
                run_store=first_store,
            )
            first_thread = threading.Thread(target=first_server.serve_forever, daemon=True)
            first_thread.start()
            try:
                request = Request(
                    f"http://127.0.0.1:{first_server.server_address[1]}/api/simulations",
                    data=json.dumps({"scenario_id": "industrial_fire"}).encode("utf-8"),
                    method="POST",
                    headers={"Content-Type": "application/json"},
                )
                with urlopen(request, timeout=3) as response:
                    self.assertEqual(response.status, 201)
                    created = json.loads(response.read())
                run_id = created["run_id"]
                expected_result = created["result"]
            finally:
                first_server.shutdown()
                first_server.server_close()
                first_thread.join(timeout=3)

            second_store = SQLiteRunStore(database)
            second_server = MindHTTPServer(
                ("127.0.0.1", 0),
                MindRequestHandler,
                run_store=second_store,
            )
            second_thread = threading.Thread(target=second_server.serve_forever, daemon=True)
            second_thread.start()
            try:
                with urlopen(
                    f"http://127.0.0.1:{second_server.server_address[1]}/api/simulations/{run_id}",
                    timeout=3,
                ) as response:
                    self.assertEqual(response.status, 200)
                    saved = json.loads(response.read())
                self.assertEqual(saved["result"], expected_result)

                with urlopen(
                    f"http://127.0.0.1:{second_server.server_address[1]}/api/simulations/{run_id}/export?format=csv",
                    timeout=3,
                ) as response:
                    self.assertEqual(response.status, 200)
                    self.assertIn(b"record_type,run_id", response.read()[:128])
            finally:
                second_server.shutdown()
                second_server.server_close()
                second_thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
