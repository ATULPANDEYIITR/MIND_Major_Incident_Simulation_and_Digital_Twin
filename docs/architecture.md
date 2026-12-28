# Architecture

## Runtime shape

MIND is a single-process, local-first application:

```text
Browser
  | same-origin HTTP / JSON
  v
Python standard-library HTTP server
  |-- Static dashboard assets (allow-listed files)
  |-- Scenario catalogue
  |-- Input validation
  v
Deterministic simulation engine
  |-- Scenario and asset graph
  |-- Time-step propagation
  |-- Weighted impact and recovery indicators
  v
Run-history repository
  |-- bounded in-memory store (default)
  |-- SQLite store (optional, local file)
```

The server uses only the Python standard library. Run results use a bounded in-memory store by default; setting `MIND_DB_PATH` selects a local SQLite store so run history survives process restarts. Both stores enforce the 100-run retention cap. Scenarios are bundled in code and are not edited through the HTTP interface. SQLite is a single-host persistence option, not a distributed database or multi-user access-control layer.

## Main modules

- `mind.models`: immutable domain types and validation.
- `mind.catalog`: generic training scenarios and asset dependency graphs.
- `mind.engine`: deterministic time-step calculation and result summaries.
- `mind.server`: bounded JSON parsing, API routing, static asset allow-list, response security headers, run fingerprints, CSV exports, comparisons, and run-store integration.
- `mind.storage`: thread-safe bounded in-memory and optional SQLite run-history adapters with a versioned schema.
- `mind.static`: accessible responsive dashboard.
- `main.py`: command-line interface for serving, listing scenarios, and running a local simulation.

## API contract

- `GET /api/health`: process readiness and application version.
- `GET /api/scenarios`: scenario catalogue summary.
- `GET /api/scenarios/{scenario_id}`: one scenario and its asset graph.
- `POST /api/simulations`: run a scenario using validated parameters.
- `GET /api/simulations/{run_id}`: retrieve a run created by this process.
- `GET /api/simulations/{run_id}/export?format=csv`: download run metadata, summary, timeline, and asset outcomes as CSV.
- `POST /api/simulations/compare`: compare 2–5 parameter variants for one scenario against the first variant.

Simulation and comparison requests are bounded to a 16 KiB JSON body. Comparison batches are capped at five variants and reuse the same domain validation as ordinary simulations. Each saved run includes a UTC timestamp and SHA-256 fingerprint of the normalized scenario definition (including its asset dependency graph), parameters, and engine version. CSV exports are generated from the stored run record and do not create server-side files. The server does not accept arbitrary filesystem paths, proxy external URLs, or expose a write API for scenario definitions.

## Operational model

The application is stateless except for in-memory simulation history. Run it behind a trusted reverse proxy only when remote access is required. Use TLS, authentication, network segmentation, and an approved access policy before exposing it beyond a single-user workstation. No production deployment target or live integration is assumed.
