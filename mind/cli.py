"""CLI commands for serving and exercising the MIND model."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from . import __version__
from .catalog import SCENARIOS, get_scenario
from .engine import run_simulation
from .graph_analysis import analyze_dependency_graph
from .models import SimulationParameters, scenario_to_dict
from .scenario_io import load_scenario_file
from .server import MindHTTPServer, MindRequestHandler


def _serve(args: argparse.Namespace) -> int:
    server = MindHTTPServer((args.host, args.port), MindRequestHandler)
    print(f"MIND {__version__} listening at http://{args.host}:{server.server_address[1]}")
    print("Press Ctrl+C to stop. Run results are stored in memory only.")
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


def _analyze(args: argparse.Namespace) -> int:
    scenario = load_scenario_file(args.scenario_file) if args.scenario_file else get_scenario(args.scenario)
    print(json.dumps(analyze_dependency_graph(scenario), indent=2))
    return 0


def _validate_scenario(args: argparse.Namespace) -> int:
    scenario = load_scenario_file(args.path)
    print(json.dumps({"valid": True, "schema_version": 1, "scenario": scenario_to_dict(scenario)}, indent=2))
    return 0


def _simulate(args: argparse.Namespace) -> int:
    scenario = load_scenario_file(args.scenario_file) if args.scenario_file else get_scenario(args.scenario)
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
    scenario_source = simulate.add_mutually_exclusive_group()
    scenario_source.add_argument("--scenario", choices=sorted(s.scenario_id for s in SCENARIOS), default="industrial_fire")
    scenario_source.add_argument("--scenario-file", type=Path, help="run a validated custom scenario JSON file")
    simulate.add_argument("--response-delay", type=int, default=30, dest="response_delay")
    simulate.add_argument("--response-units", type=int, default=3, dest="response_units")
    simulate.add_argument("--intensity", type=float, default=1.0)
    simulate.add_argument("--horizon", type=int, default=240)
    simulate.set_defaults(handler=_simulate)
    validate = commands.add_parser("validate-scenario", help="validate and print a custom scenario JSON file")
    validate.add_argument("path", type=Path, help="path to a version-1 scenario JSON file")
    validate.set_defaults(handler=_validate_scenario)
    analyze = commands.add_parser("analyze", help="analyze asset dependency graph structure")
    analysis_source = analyze.add_mutually_exclusive_group()
    analysis_source.add_argument("--scenario", choices=sorted(s.scenario_id for s in SCENARIOS), default="industrial_fire")
    analysis_source.add_argument("--scenario-file", type=Path, help="analyze a validated custom scenario JSON file")
    analyze.set_defaults(handler=_analyze)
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
