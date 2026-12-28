"""CLI commands for serving and exercising the MIND model."""
from __future__ import annotations

import argparse
import json
import os

from . import __version__
from .catalog import SCENARIOS, get_scenario
from .engine import run_simulation
from .models import SimulationParameters
from .server import MindHTTPServer, MindRequestHandler


def _serve(args: argparse.Namespace) -> int:
    server = MindHTTPServer((args.host, args.port), MindRequestHandler)
    print(f"MIND {__version__} listening at http://{args.host}:{server.server_address[1]}")
    print("Press Ctrl+C to stop.")
    if os.environ.get("MIND_DB_PATH", "").strip():
        print("Run history persists in the configured local SQLite database (100-run retention).")
    else:
        print("Run history is stored in bounded process memory and clears when the server stops.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping MIND...")
    finally:
        server.server_close()
    return 0


def _scenarios(_: argparse.Namespace) -> int:
    for scenario in SCENARIOS:
        print(f"{scenario.scenario_id:18} {scenario.name} ({len(scenario.assets)} assets)")
        print(f"  {scenario.description}")
    return 0


def _simulate(args: argparse.Namespace) -> int:
    scenario = get_scenario(args.scenario)
    parameters = SimulationParameters(
        response_delay_minutes=args.response_delay,
        response_units=args.response_units,
        intensity_multiplier=args.intensity,
        horizon_minutes=args.horizon,
    )
    print(json.dumps(run_simulation(scenario, parameters), indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mind", description="MIND major-incident exercise simulator and digital twin.")
    parser.add_argument("--version", action="version", version=f"MIND {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="start the local web dashboard and API")
    serve.add_argument("--host", default=os.environ.get("MIND_HOST", "127.0.0.1"))
    serve.add_argument("--port", type=int, default=int(os.environ.get("MIND_PORT", "8080")))
    serve.set_defaults(handler=_serve)
    scenarios = commands.add_parser("scenarios", help="list the built-in exercise scenarios")
    scenarios.set_defaults(handler=_scenarios)
    simulate = commands.add_parser("simulate", help="run a scenario from the terminal")
    simulate.add_argument("--scenario", choices=sorted(s.scenario_id for s in SCENARIOS), default="industrial_fire")
    simulate.add_argument("--response-delay", type=int, default=30, dest="response_delay")
    simulate.add_argument("--response-units", type=int, default=3, dest="response_units")
    simulate.add_argument("--intensity", type=float, default=1.0)
    simulate.add_argument("--horizon", type=int, default=240)
    simulate.set_defaults(handler=_simulate)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "serve" and not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    try:
        return args.handler(args)
    except (TypeError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    return 2
