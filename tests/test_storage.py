import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from mind.storage import (
    InMemoryRunStore,
    RunStoreError,
    SCHEMA_VERSION,
    SQLiteRunStore,
    create_run_store,
)

def build_result(run_id):
    return {
        "scenario_id": "industrial_fire",
        "summary": {"peak_risk_score": 42.5},
        "run_metadata": {
            "run_id": run_id,
            "created_at_utc": "2026-12-28T04:00:00Z",
            "input_fingerprint": "a" * 64,
        },
    }


class InMemoryRunStoreTests(unittest.TestCase):
    def test_history_is_bounded_and_keeps_latest_records(self):
        store = InMemoryRunStore(max_runs=2)
        store.save("run-1", build_result("run-1"))
        store.save("run-2", build_result("run-2"))
        store.save("run-3", build_result("run-3"))
        self.assertEqual(store.count(), 2)
        self.assertIsNone(store.get("run-1"))
        self.assertEqual(store.get("run-3")["run_metadata"]["run_id"], "run-3")

    def test_invalid_limits_and_records_are_rejected(self):
        with self.assertRaises(ValueError):
            InMemoryRunStore(max_runs=True)
        with self.assertRaises(ValueError):
            InMemoryRunStore(max_runs=0)
        with self.assertRaises(ValueError):
            InMemoryRunStore().save("", {})
        with self.assertRaises(TypeError):
            InMemoryRunStore().save(123, {})
        with self.assertRaises(TypeError):
            InMemoryRunStore().save("run-invalid", [])


class SQLiteRunStoreTests(unittest.TestCase):
    def test_runs_survive_store_recreation_and_round_trip(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Path(temporary_directory) / "nested" / "runs.sqlite3"
            first_store = SQLiteRunStore(database)
            expected = build_result("run-a")
            first_store.save("run-a", expected)

            reopened_store = SQLiteRunStore(database)
            self.assertEqual(reopened_store.get("run-a"), expected)
            self.assertEqual(reopened_store.count(), 1)

    def test_retention_keeps_only_newest_insertions(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            store = SQLiteRunStore(Path(temporary_directory) / "runs.sqlite3", max_runs=2)
            for index in range(4):
                run_id = f"run-{index}"
                store.save(run_id, build_result(run_id))
            self.assertEqual(store.count(), 2)
            self.assertIsNone(store.get("run-0"))
            self.assertIsNone(store.get("run-1"))
            self.assertIsNotNone(store.get("run-2"))
            self.assertIsNotNone(store.get("run-3"))

    def test_existing_run_id_is_replaced_without_duplicate_rows(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            store = SQLiteRunStore(Path(temporary_directory) / "runs.sqlite3")
            first = build_result("run-a")
            second = build_result("run-a")
            second["summary"]["peak_risk_score"] = 20.0
            store.save("run-a", first)
            store.save("run-a", second)
            self.assertEqual(store.count(), 1)
            self.assertEqual(store.get("run-a")["summary"]["peak_risk_score"], 20.0)

    def test_schema_version_is_recorded_and_newer_versions_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Path(temporary_directory) / "runs.sqlite3"
            SQLiteRunStore(database)
            with sqlite3.connect(database) as connection:
                version = connection.execute("PRAGMA user_version").fetchone()[0]
            self.assertEqual(version, SCHEMA_VERSION)

            with sqlite3.connect(database) as connection:
                connection.execute("PRAGMA user_version = 99")
            with self.assertRaisesRegex(RunStoreError, "newer than supported"):
                SQLiteRunStore(database)

    def test_non_json_finite_values_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            store = SQLiteRunStore(Path(temporary_directory) / "runs.sqlite3")
            invalid = build_result("run-a")
            invalid["summary"]["invalid"] = float("nan")
            with self.assertRaisesRegex(ValueError, "finite JSON"):
                store.save("run-a", invalid)

    def test_concurrent_writes_keep_database_valid(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            store = SQLiteRunStore(Path(temporary_directory) / "runs.sqlite3", max_runs=20)

            def save(index):
                run_id = f"run-{index}"
                store.save(run_id, build_result(run_id))

            with ThreadPoolExecutor(max_workers=8) as executor:
                list(executor.map(save, range(16)))
            self.assertEqual(store.count(), 16)
            self.assertIsNotNone(store.get("run-15"))


class RunStoreFactoryTests(unittest.TestCase):
    def test_factory_defaults_to_memory_when_database_path_is_empty(self):
        with patch.dict("os.environ", {"MIND_DB_PATH": ""}):
            self.assertIsInstance(create_run_store(), InMemoryRunStore)

    def test_factory_uses_configured_sqlite_path(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Path(temporary_directory) / "runs.sqlite3"
            with patch.dict("os.environ", {"MIND_DB_PATH": str(database)}):
                store = create_run_store()
            self.assertIsInstance(store, SQLiteRunStore)
            self.assertEqual(store.database_path, database)


if __name__ == "__main__":
    unittest.main()
