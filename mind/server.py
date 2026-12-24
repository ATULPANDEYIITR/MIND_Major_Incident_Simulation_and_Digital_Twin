"""Hardened standard-library HTTP interface for MIND."""
from __future__ import annotations

import json
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from . import __version__
from .catalog import SCENARIOS, get_scenario
from .engine import run_simulation
from .models import SimulationParameters, scenario_to_dict

MAX_BODY_BYTES = 16 * 1024
MAX_RUN_HISTORY = 100
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/assets/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/assets/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
STATIC_ROOT = Path(__file__).resolve().parent / "static"


class MindHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address, RequestHandlerClass):
        super().__init__(server_address, RequestHandlerClass)
        self.runs: dict[str, dict] = {}
        self.runs_lock = threading.Lock()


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

    def _send_bytes(self, status: int, payload: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self._security_headers()
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, body, "application/json; charset=utf-8")

    def _error(self, status: int, code: str, message: str) -> None:
        self._send_json(status, {"error": {"code": code, "message": message}})

    def do_GET(self) -> None:
        path = unquote(urlsplit(self.path).path)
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
        if path.startswith("/api/simulations/"):
            run_id = path.removeprefix("/api/simulations/")
            if "/" in run_id or not run_id:
                self._error(404, "not_found", "Simulation run not found")
                return
            with self.server.runs_lock:
                result = self.server.runs.get(run_id)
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
        if urlsplit(self.path).path != "/api/simulations":
            self._error(404, "not_found", "Resource not found")
            return
        media_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if media_type != "application/json":
            self._error(415, "unsupported_media_type", "Content-Type must be application/json")
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            length = -1
        if length < 0:
            self._error(400, "invalid_content_length", "A valid Content-Length is required")
            return
        if length > MAX_BODY_BYTES:
            self._error(413, "payload_too_large", f"Request body must not exceed {MAX_BODY_BYTES} bytes")
            return
        raw = self.rfile.read(length)
        if len(raw) != length:
            self._error(400, "incomplete_body", "Request body was incomplete")
            return
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._error(400, "invalid_json", "Request body must be valid UTF-8 JSON")
            return
        if not isinstance(payload, dict):
            self._error(400, "invalid_payload", "Request body must be a JSON object")
            return
        allowed = {"scenario_id", "response_delay_minutes", "response_units", "intensity_multiplier", "horizon_minutes"}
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
            parameters = SimulationParameters(
                response_delay_minutes=payload.get("response_delay_minutes", 30),
                response_units=payload.get("response_units", 3),
                intensity_multiplier=payload.get("intensity_multiplier", 1.0),
                horizon_minutes=payload.get("horizon_minutes", 240),
            )
        except KeyError:
            self._error(404, "scenario_not_found", "The requested scenario does not exist")
            return
        except (TypeError, ValueError) as exc:
            self._error(400, "validation_error", str(exc))
            return
        result = run_simulation(scenario, parameters)
        run_id = uuid.uuid4().hex
        with self.server.runs_lock:
            if len(self.server.runs) >= MAX_RUN_HISTORY:
                del self.server.runs[next(iter(self.server.runs))]
            self.server.runs[run_id] = result
        self._send_json(201, {"run_id": run_id, "result": result})

    def log_message(self, format: str, *args) -> None:
        # The default handler logs client IP addresses and full request targets.
        # Keep those identifiers out of application logs; production ingress
        # logging should be configured independently with an approved policy.
        return None
