# Changelog

## Unreleased
- Add strict version-1 JSON custom scenario loading with duplicate-key, field, type, size, finite-number, and dependency DAG validation.
- Add CLI commands to validate, simulate, and analyze custom scenario files without changing built-in scenario behavior.
- Add dependency graph diagnostics for graph depth, direct/transitive dependants, source/terminal nodes, and documented structural bottleneck candidates.
- Add a fictional example scenario, authoring and graph-analysis guides, and expanded unit/CLI tests.

All notable project changes are recorded here.

## [1.0.0] - 2026-12-24

### Added
- Deterministic Python simulation engine with validated scenario and asset models.
- Generic industrial fire, urban flood disruption, and regional utility outage exercise scenarios.
- Local HTTP API, in-memory bounded run history, and responsive accessible dashboard.
- CLI commands for serving the dashboard, listing scenarios, and running simulations.
- C++17 reference target and CTest smoke test.
- Python unit and HTTP integration tests, GitHub Actions CI, Dockerfile, and security documentation.
- Architecture, model assumptions, safe-use guidance, delivery plan, and progress tracking.

### Security
- Loopback server default, 16 KiB request-body limit, strict input validation, allow-listed static assets, and response security headers.
- Non-root container runtime and bounded in-memory simulation history.

### Notes
- Simulation output is illustrative and deterministic; it is not calibrated for operational safety decisions.
- No paid hosting, live operational integration, authentication service, or persistent database is configured.
