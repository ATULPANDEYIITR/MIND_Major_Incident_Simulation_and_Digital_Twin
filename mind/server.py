"""Hardened standard-library HTTP interface for MIND."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import threading
import uuid
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from . import __version__
from .catalog import SCENARIOS, get_scenario
from .engine import ENGINE_VERSION, run_simulation
from .models import SimulationParameters, scenario_to_dict
from .storage import RunStoreError, create_run_store

MAX_BODY_BYTES = 16 * 1024
MAX_RUN_HISTORY = 100
MAX_COMPARISON_VARIANTS = 5
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/assets/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/assets/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
STATIC_ROOT = Path(__file__).resolve().parent / "static"
PARAMETER_FIELDS = {
    "response_delay_minutes",
    "response_units",
    "intensity_multiplier",
    "horizon_minutes",
}
EXPORT_COLUMNS = [
    "record_type",
    "run_id",
    "created_at_utc",
    "input_fingerprint",
    "scenario_id",
    "scenario_name",
    "minute",
    "risk_score",
    "pressure",
    "impacted_assets",
    "population_at_risk",
    "asset_id",
    "asset_name",
    "category",
    "criticality",
    "peak_impact",
    "status",
    "depends_on",
]


class MindHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address, RequestHandlerClass, run_store=None):
        super().__init__(server_address, RequestHandlerClass)
        self.run_store = run_store if run_store is not None else create_run_store(max_runs=MAX_RUN_HISTORY)


class MindRequestHandler(BaseHTTPRequestHandler):
    server_version = "MIND"
    sys_version = ""

    def _security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
        )
        self.send_header("Cache-Control", "no-store")

    def _send_bytes(
        self,
        status: int,
        payload: bytes,
        content_type: str,
        download_name: str | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        if download_name:
            self.send_header("Content-Disposition", f'attachment; filename="{download_name}"')
        self._security_headers()
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, body, "application/json; charset=utf-8")

    def _error(self, status: int, code: str, message: str) -> None:
        self._send_json(status, {"error": {"code": code, "message": message}})

    def _load_run(self, run_id: str) -> tuple[dict | None, bool]:
        store = getattr(self.server, "run_store", None)
        if store is not None:
            try:
                return store.get(run_id), False
            except RunStoreError:
                self._error(503, "run_store_unavailable", "Run history is temporarily unavailable")
                return None, True
        with self.server.runs_lock:
            return self.server.runs.get(run_id), False

    def _save_run(self, run_id: str, result: dict) -> bool:
        store = getattr(self.server, "run_store", None)
        if store is not None:
            try:
                store.save(run_id, result)
                return True
            except RunStoreError:
                self._error(503, "run_store_unavailable", "Run history could not be saved")
                return False
        with self.server.runs_lock:
            if len(self.server.runs) >= MAX_RUN_HISTORY:
                del self.server.runs[next(iter(self.server.runs))]
            self.server.runs[run_id] = result
        return True

    def _read_json_payload(self) -> dict | None:
        media_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if media_type != "application/json":
            self._error(415, "unsupported_media_type", "Content-Type must be application/json")
            return None
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            length = -1
        if length < 0:
            self._error(400, "invalid_content_length", "A valid Content-Length is required")
            return None
        if length > MAX_BODY_BYTES:
            self._error(
                413,
                "payload_too_large",
                f"Request body must not exceed {MAX_BODY_BYTES} bytes",
            )
            return None
        raw = self.rfile.read(length)
        if len(raw) != length:
            self._error(400, "incomplete_body", "Request body was incomplete")
            return None
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._error(400, "invalid_json", "Request body must be valid UTF-8 JSON")
            return None
        if not isinstance(payload, dict):
            self._error(400, "invalid_payload", "Request body must be a JSON object")
            return None
        return payload

    @staticmethod
    def _parameters(payload: dict) -> SimulationParameters:
        return SimulationParameters(
            response_delay_minutes=payload.get("response_delay_minutes", 30),
            response_units=payload.get("response_units", 3),
            intensity_multiplier=payload.get("intensity_multiplier", 1.0),
            horizon_minutes=payload.get("horizon_minutes", 240),
        )

    @staticmethod
    def _parameter_dict(parameters: SimulationParameters) -> dict:
        return {
            "response_delay_minutes": parameters.response_delay_minutes,
            "response_units": parameters.response_units,
            "intensity_multiplier": parameters.intensity_multiplier,
            "horizon_minutes": parameters.horizon_minutes,
        }

    def _create_simulation(self, payload: dict) -> None:
        allowed = {"scenario_id", *PARAMETER_FIELDS}
        unknown = set(payload) - allowed
        if unknown:
            self._error(400, "unknown_fields", f"Unsupported fields: {', '.join(sorted(unknown))}")
            return
        scenario_id = payload.get("scenario_id")
        if not isinstance(scenario_id, str):
            self._error(400, "invalid_scenario", "scenario_id is required and must be a string")
            return
        try:
            scenario = get_scenario(scenario_id)
            parameters = self._parameters(payload)
        except KeyError:
            self._error(404, "scenario_not_found", "The requested scenario does not exist")
            return
        except (TypeError, ValueError) as exc:
            self._error(400, "validation_error", str(exc))
            return

        run_id = uuid.uuid4().hex
        normalized_input = {
            "scenario": scenario_to_dict(scenario),
            "parameters": self._parameter_dict(parameters),
            "engine_version": ENGINE_VERSION,
        }
        fingerprint = hashlib.sha256(
            json.dumps(normalized_input, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        result = run_simulation(scenario, parameters)
        result["run_metadata"] = {
            "run_id": run_id,
            "created_at_utc": datetime.now(UTC).isoformat(timespec="seconds").replace(
                "+00:00", "Z"
            ),
            "input_fingerprint": fingerprint,
            "engine_version": ENGINE_VERSION,
            "deterministic": True,
        }
        if not self._save_run(run_id, result):
            return
        self._send_json(201, {"run_id": run_id, "result": result})

    def _compare_simulations(self, payload: dict) -> None:
        unknown = set(payload) - {"scenario_id", "runs"}
        if unknown:
            self._error(400, "unknown_fields", f"Unsupported fields: {', '.join(sorted(unknown))}")
            return
        scenario_id = payload.get("scenario_id")
        variants = payload.get("runs")
        if not isinstance(scenario_id, str):
            self._error(400, "invalid_scenario", "scenario_id is required and must be a string")
            return
        if not isinstance(variants, list) or not 2 <= len(variants) <= MAX_COMPARISON_VARIANTS:
            self._error(
                400,
                "invalid_comparison",
                f"runs must contain between 2 and {MAX_COMPARISON_VARIANTS} variants",
            )
            return
        try:
            scenario = get_scenario(scenario_id)
        except KeyError:
            self._error(404, "scenario_not_found", "The requested scenario does not exist")
            return

        parsed_variants: list[tuple[str, SimulationParameters]] = []
        labels: set[str] = set()
        for index, variant in enumerate(variants, start=1):
            if not isinstance(variant, dict):
                self._error(400, "invalid_comparison", f"Variant {index} must be a JSON object")
                return
            unknown_fields = set(variant) - (PARAMETER_FIELDS | {"label"})
            if unknown_fields:
                self._error(
                    400,
                    "unknown_fields",
                    f"Unsupported fields in variant {index}: {', '.join(sorted(unknown_fields))}",
                )
                return
            label = variant.get("label", f"Option {index}")
            if (
                not isinstance(label, str)
                or not 1 <= len(label.strip()) <= 40
                or not label.strip().isprintable()
            ):
                self._error(
                    400,
                    "invalid_comparison_label",
                    f"Variant {index} label must contain 1-40 printable characters",
                )
                return
            label = label.strip()
            if label.casefold() in labels:
                self._error(400, "duplicate_comparison_label", "Variant labels must be unique")
                return
            labels.add(label.casefold())
            try:
                parameters = self._parameters(variant)
            except (TypeError, ValueError) as exc:
                self._error(400, "validation_error", f"Variant {index}: {exc}")
                return
            parsed_variants.append((label, parameters))

        summaries = []
        for label, parameters in parsed_variants:
            result = run_simulation(scenario, parameters)
            summaries.append(
                {
                    "label": label,
                    "parameters": self._parameter_dict(parameters),
                    "summary": result["summary"],
                }
            )
        baseline = summaries[0]["summary"]
        for item in summaries:
            summary = item["summary"]
            recovery = summary["recovery_minutes"]
            baseline_recovery = baseline["recovery_minutes"]
            item["delta_vs_baseline"] = {
                "peak_risk_score": round(
                    summary["peak_risk_score"] - baseline["peak_risk_score"], 1
                ),
                "peak_population_at_risk": (
                    summary["peak_population_at_risk"] - baseline["peak_population_at_risk"]
                ),
                "peak_impacted_assets": (
                    summary["peak_impacted_assets"] - baseline["peak_impacted_assets"]
                ),
                "recovery_minutes": (
                    recovery - baseline_recovery
                    if recovery is not None and baseline_recovery is not None
                    else None
                ),
            }
        self._send_json(
            200,
            {
                "scenario_id": scenario.scenario_id,
                "scenario_name": scenario.name,
                "baseline_label": summaries[0]["label"],
                "variants": summaries,
                "model_notice": (
                    "Illustrative comparison only; deltas are model outputs, not operational advice."
                ),
            },
        )

    def _export_run(self, run_id: str, result: dict) -> None:
        output = io.StringIO(newline="")
        writer = csv.writer(output, lineterminator="\n")
        metadata = result.get("run_metadata", {})
        writer.writerow(EXPORT_COLUMNS)
        writer.writerow(
            [
                "metadata",
                run_id,
                metadata.get("created_at_utc", ""),
                metadata.get("input_fingerprint", ""),
                result.get("scenario_id", ""),
                result.get("scenario_name", ""),
            ]
        )
        summary = result["summary"]
        writer.writerow(
            [
                "summary",
                run_id,
                metadata.get("created_at_utc", ""),
                metadata.get("input_fingerprint", ""),
                result.get("scenario_id", ""),
                result.get("scenario_name", ""),
                "",
                summary.get("peak_risk_score"),
                "",
                summary.get("peak_impacted_assets"),
                summary.get("peak_population_at_risk"),
            ]
        )
        for point in result["timeline"]:
            writer.writerow(
                [
                    "timeline",
                    run_id,
                    metadata.get("created_at_utc", ""),
                    metadata.get("input_fingerprint", ""),
                    result.get("scenario_id", ""),
                    result.get("scenario_name", ""),
                    point["minute"],
                    point["risk_score"],
                    point["pressure"],
                    point["impacted_assets"],
                    point["population_at_risk"],
                ]
            )
        for asset in result["asset_results"]:
            writer.writerow(
                [
                    "asset",
                    run_id,
                    metadata.get("created_at_utc", ""),
                    metadata.get("input_fingerprint", ""),
                    result.get("scenario_id", ""),
                    result.get("scenario_name", ""),
                    "",
                    "",
                    "",
                    "",
                    "",
                    asset["asset_id"],
                    asset["name"],
                    asset["category"],
                    asset["criticality"],
                    asset["peak_impact"],
                    asset["status"],
                    ";".join(asset["depends_on"]),
                ]
            )
        filename = f"mind-{run_id}.csv"
        self._send_bytes(
            200,
            output.getvalue().encode("utf-8"),
            "text/csv; charset=utf-8",
            download_name=filename,
        )

    def do_GET(self) -> None:
        parsed = urlsplit(self.path)
        path = unquote(parsed.path)
        if path == "/api/health":
            self._send_json(200, {"status": "ok", "name": "MIND", "version": __version__})
            return
        if path == "/api/scenarios":
            self._send_json(200, {"scenarios": [scenario_to_dict(item) for item in SCENARIOS]})
            return
        if path.startswith("/api/scenarios/"):
            scenario_id = path.removeprefix("/api/scenarios/")
            if "/" in scenario_id or not scenario_id:
                self._error(404, "not_found", "Scenario not found")
                return
            try:
                scenario = get_scenario(scenario_id)
            except KeyError:
                self._error(404, "not_found", "Scenario not found")
                return
            self._send_json(200, {"scenario": scenario_to_dict(scenario)})
            return
        segments = path.split("/")
        if len(segments) == 5 and segments[1:3] == ["api", "simulations"]:
            run_id, action = segments[3], segments[4]
            if action == "export" and run_id:
                export_format = parse_qs(parsed.query).get("format", ["csv"])
                if export_format != ["csv"]:
                    self._error(400, "unsupported_export_format", "Only format=csv is supported")
                    return
                result, store_failed = self._load_run(run_id)
                if store_failed:
                    return
                if result is None:
                    self._error(404, "not_found", "Simulation run not found")
                    return
                self._export_run(run_id, result)
                return
            self._error(404, "not_found", "Resource not found")
            return
        if len(segments) == 4 and segments[1:3] == ["api", "simulations"]:
            run_id = segments[3]
            if not run_id:
                self._error(404, "not_found", "Simulation run not found")
                return
            result, store_failed = self._load_run(run_id)
            if store_failed:
                return
            if result is None:
                self._error(404, "not_found", "Simulation run not found")
                return
            self._send_json(200, {"run_id": run_id, "result": result})
            return
        if path in STATIC_FILES:
            filename, content_type = STATIC_FILES[path]
            try:
                data = (STATIC_ROOT / filename).read_bytes()
            except OSError:
                self._error(500, "asset_unavailable", "A dashboard asset is unavailable")
                return
            self._send_bytes(200, data, content_type)
            return
        self._error(404, "not_found", "Resource not found")

    def do_HEAD(self) -> None:
        self.do_GET()

    def _method_not_allowed(self) -> None:
        self._error(405, "method_not_allowed", "This HTTP method is not supported for the requested resource")

    def do_PUT(self) -> None:
        self._method_not_allowed()

    def do_PATCH(self) -> None:
        self._method_not_allowed()

    def do_DELETE(self) -> None:
        self._method_not_allowed()

    def do_OPTIONS(self) -> None:
        self._method_not_allowed()

    def do_POST(self) -> None:
        path = unquote(urlsplit(self.path).path)
        if path not in {"/api/simulations", "/api/simulations/compare"}:
            self._error(404, "not_found", "Resource not found")
            return
        payload = self._read_json_payload()
        if payload is None:
            return
        if path == "/api/simulations/compare":
            self._compare_simulations(payload)
        else:
            self._create_simulation(payload)

    def log_message(self, format: str, *args) -> None:
        # The default handler logs client IP addresses and full request targets.
        # Keep those identifiers out of application logs; production ingress
        # logging should be configured independently with an approved policy.
        return None
