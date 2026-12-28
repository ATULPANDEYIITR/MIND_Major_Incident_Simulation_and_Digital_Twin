# Changelog

## Unreleased
- Add optional SQLite run-history persistence with schema versioning, bounded retention, and restart-safe retrieval.
- Add storage adapters for bounded process-local memory and local SQLite databases.
- Add storage unit, concurrency, schema-version, and HTTP restart-persistence integration tests.
- Add reproducible run metadata with UTC creation timestamps and SHA-256 input fingerprints.
- Add bounded 2–5 variant response-plan comparison API and dashboard comparison table.
- Add downloadable CSV audit export covering run metadata, summary, time-series checkpoints, and asset outcomes.
- Expand HTTP integration coverage for comparisons, validation boundaries, run metadata, and exports.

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
