"""Thread-safe in-memory and durable SQLite run-history stores."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from collections import OrderedDict
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

SCHEMA_VERSION = 1


class RunStoreError(RuntimeError):
    """Raised when run history cannot be read or written safely."""


def _validate_max_runs(max_runs: int) -> None:
    if isinstance(max_runs, bool) or not isinstance(max_runs, int) or max_runs < 1:
        raise ValueError("max_runs must be a positive integer")


def _validate_record(run_id: str, result: dict) -> None:
    if not isinstance(run_id, str):
        raise TypeError("run_id must be a string")
    if not run_id or len(run_id) > 128:
        raise ValueError("run_id must be non-empty and at most 128 characters")
    if not isinstance(result, dict):
        raise TypeError("run result must be a JSON object")


class InMemoryRunStore:
    """Bounded process-local history used when durable storage is not configured."""

    def __init__(self, max_runs: int = 100) -> None:
        _validate_max_runs(max_runs)
        self._max_runs = max_runs
        self._runs: OrderedDict[str, dict] = OrderedDict()
        self._lock = threading.RLock()

    def save(self, run_id: str, result: dict) -> None:
        _validate_record(run_id, result)
        with self._lock:
            self._runs.pop(run_id, None)
            self._runs[run_id] = result
            while len(self._runs) > self._max_runs:
                self._runs.popitem(last=False)

    def get(self, run_id: str) -> dict | None:
        with self._lock:
            return self._runs.get(run_id)

    def count(self) -> int:
        with self._lock:
            return len(self._runs)


class SQLiteRunStore:
    """SQLite-backed run history with a schema version and bounded retention.

    Each operation uses its own connection, so the store can be shared by
    ThreadingHTTPServer request threads without sharing sqlite3 connections.
    """

    def __init__(self, database_path: str | Path, max_runs: int = 100) -> None:
        _validate_max_runs(max_runs)
        raw_path = os.fspath(database_path)
        if not raw_path.strip() or raw_path == ":memory:":
            raise ValueError("database_path must be a persistent SQLite file path")
        self._path = Path(raw_path).expanduser()
        self._max_runs = max_runs
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise RunStoreError("could not prepare the run-history directory") from exc
        self._initialize()

    @property
    def database_path(self) -> Path:
        return self._path

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path, timeout=5.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 5000")
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        try:
            with closing(self._connect()) as connection:
                connection.execute("PRAGMA journal_mode = WAL")
                version = int(connection.execute("PRAGMA user_version").fetchone()[0])
                if version > SCHEMA_VERSION:
                    raise RunStoreError(
                        f"database schema version {version} is newer than supported version {SCHEMA_VERSION}"
                    )
                with connection:
                    if version == 0:
                        connection.execute(
                            """
                            CREATE TABLE simulation_runs (
                                run_id TEXT PRIMARY KEY NOT NULL,
                                created_at_utc TEXT NOT NULL,
                                input_fingerprint TEXT NOT NULL,
                                result_json TEXT NOT NULL,
                                stored_at_utc TEXT NOT NULL
                            )
                            """
                        )
                        connection.execute(
                            "CREATE INDEX idx_simulation_runs_stored_at "
                            "ON simulation_runs(stored_at_utc)"
                        )
                        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        except RunStoreError:
            raise
        except sqlite3.Error as exc:
            raise RunStoreError("could not initialize the run-history database") from exc

    def save(self, run_id: str, result: dict) -> None:
        _validate_record(run_id, result)
        metadata = result.get("run_metadata", {})
        created_at = metadata.get("created_at_utc") if isinstance(metadata, dict) else None
        fingerprint = metadata.get("input_fingerprint", "") if isinstance(metadata, dict) else ""
        if not isinstance(created_at, str) or not created_at:
            created_at = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
        if not isinstance(fingerprint, str):
            fingerprint = ""
        try:
            result_json = json.dumps(
                result,
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("run result must contain finite JSON-compatible values") from exc

        stored_at = datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
        try:
            with closing(self._connect()) as connection, connection:
                connection.execute(
                    """
                    INSERT OR REPLACE INTO simulation_runs
                        (run_id, created_at_utc, input_fingerprint, result_json, stored_at_utc)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (run_id, created_at, fingerprint, result_json, stored_at),
                )
                connection.execute(
                    """
                    DELETE FROM simulation_runs
                    WHERE run_id IN (
                        SELECT run_id FROM simulation_runs
                        ORDER BY rowid DESC
                        LIMIT -1 OFFSET ?
                    )
                    """,
                    (self._max_runs,),
                )
        except sqlite3.Error as exc:
            raise RunStoreError("could not save simulation run history") from exc

    def get(self, run_id: str) -> dict | None:
        try:
            with closing(self._connect()) as connection:
                row = connection.execute(
                    "SELECT result_json FROM simulation_runs WHERE run_id = ?",
                    (run_id,),
                ).fetchone()
        except sqlite3.Error as exc:
            raise RunStoreError("could not read simulation run history") from exc
        if row is None:
            return None
        try:
            result = json.loads(row["result_json"])
        except json.JSONDecodeError as exc:
            raise RunStoreError("stored simulation run is not valid JSON") from exc
        if not isinstance(result, dict):
            raise RunStoreError("stored simulation run is not a JSON object")
        return result

    def count(self) -> int:
        try:
            with closing(self._connect()) as connection:
                row = connection.execute("SELECT COUNT(*) AS total FROM simulation_runs").fetchone()
        except sqlite3.Error as exc:
            raise RunStoreError("could not count persisted simulation runs") from exc
        return int(row["total"])


def create_run_store(max_runs: int = 100) -> InMemoryRunStore | SQLiteRunStore:
    """Select SQLite only when MIND_DB_PATH is explicitly configured."""
    database_path = os.environ.get("MIND_DB_PATH", "").strip()
    if database_path:
        return SQLiteRunStore(database_path, max_runs=max_runs)
    return InMemoryRunStore(max_runs=max_runs)
