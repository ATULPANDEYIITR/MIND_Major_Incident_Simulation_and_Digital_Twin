# MIND — Major Incident Simulation and Digital Twin

MIND is a local-first, interactive exercise environment for exploring how a major incident can affect a network of dependent assets. Select a generic scenario, adjust response assumptions, run a deterministic simulation, and inspect the impact trajectory, asset ranking, and modeled recovery signal.

> **Safe-use boundary:** MIND is an illustrative training and planning aid. It is not a calibrated digital twin of a real site, an emergency dispatch system, a certified engineering model, or a substitute for incident command, field verification, or approved emergency procedures. Never use its scores or population exposure proxy to make live safety decisions.

## What is included

- **Interactive dashboard:** responsive, keyboard-accessible control room with scenario selection, response controls, risk trajectory, asset impact ranking, exercise checkpoints, response-plan comparison, and one-click CSV export.
- **Scenario library:** generic industrial fire, urban flood disruption, and regional utility outage exercises. Each contains a small directed asset-dependency graph.
- **Deterministic simulation engine:** 15-minute steps, bounded parameters, response-delay and response-capacity assumptions, dependency propagation, weighted impact scoring, and a transparent low-impact recovery signal.
- **HTTP API:** health, scenario catalogue, simulation creation, bounded response-plan comparison, and CSV run export endpoints.
- **Run history:** bounded in-memory storage by default, with optional SQLite persistence configured through `MIND_DB_PATH`.
- **Command line:** list scenarios or run a simulation without starting the web server.
- **C++17 reference target:** independently buildable weighted-risk calculation and CTest smoke test.
- **Delivery baseline:** Python tests, GitHub Actions CI, Dockerfile, security defaults, and architecture/model notes.

## Requirements

- Python 3.11 or later.
- CMake 3.20 or later and a C++17 compiler for the optional reference target.
- No Python runtime packages or external browser assets are required.

## Quick start

From the repository root:

```bash
python main.py serve
```

Open [http://127.0.0.1:8080](http://127.0.0.1:8080). The server binds to loopback by default. Stop it with `Ctrl+C`.

### Windows PowerShell

```powershell
py -3 main.py serve
```

To choose another local port:

```powershell
$env:MIND_PORT = "8090"
py -3 main.py serve
```

The application reads `MIND_HOST`, `MIND_PORT`, and `MIND_DB_PATH` from the process environment. `.env.example` is a configuration template; the app does not load `.env` files automatically.

## Command-line usage

List the built-in scenarios:

```bash
python main.py scenarios
```

Run a scenario and print the complete JSON result:

```bash
python main.py simulate \
  --scenario industrial_fire \
  --response-delay 30 \
  --response-units 3 \
  --intensity 1.0 \
  --horizon 240
```

Available scenario IDs are `industrial_fire`, `urban_flooding`, and `utility_outage`.

## Simulation inputs

| Input | Allowed range | Default | Meaning |
|---|---:|---:|---|
| Response delay | 0–180 minutes | 30 | Minutes before modeled response capacity begins contributing |
| Response capacity | 0–20 units | 3 | Abstract response-capacity units; not real staffing or equipment counts |
| Intensity multiplier | 0.50–1.50 | 1.00 | Relative adjustment to the scenario's normalized starting intensity |
| Horizon | 60–720 minutes, in 15-minute steps | 240 | Duration of the exercise model |

The impact score is a criticality-weighted mean of the peak modeled asset impact, scaled to 0–100. The exposure proxy is derived from the scenario's configured population, modeled pressure, and weighted impact. Asset impact is influenced by direct scenario pressure and by dependencies. Response contribution ramps after the selected delay and is capped in this simplified model.

These equations are intentionally transparent and simplified. They are not calibrated to a facility, geography, hazard, or response organization. Review [the model assumptions](docs/model.md) before using results in an exercise.

## HTTP API

The dashboard and API use the same origin. API responses are JSON except for the CSV export endpoint.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/health` | Process readiness and version |
| `GET` | `/api/scenarios` | Scenario catalogue with asset definitions |
| `GET` | `/api/scenarios/{scenario_id}` | One scenario and its asset graph |
| `POST` | `/api/simulations` | Validate inputs and run a simulation |
| `GET` | `/api/simulations/{run_id}` | Retrieve a run stored in this process |
| `GET` | `/api/simulations/{run_id}/export?format=csv` | Download run metadata, summary, timeline, and asset outcomes |
| `POST` | `/api/simulations/compare` | Compare 2–5 parameter variants for one scenario |

Example request:

```json
{
  "scenario_id": "industrial_fire",
  "response_delay_minutes": 30,
  "response_units": 3,
  "intensity_multiplier": 1.0,
  "horizon_minutes": 240
}
```

Example using `curl`:

```bash
curl -sS http://127.0.0.1:8080/api/simulations \
  -H 'Content-Type: application/json' \
  -d '{"scenario_id":"industrial_fire","response_delay_minutes":30,"response_units":3,"intensity_multiplier":1.0,"horizon_minutes":240}'
```

The create endpoint returns HTTP `201`, a generated `run_id`, the summary, a 15-minute timeline, and per-asset results. Request bodies are capped at 16 KiB. Unknown fields and out-of-range values are rejected. Run history is capped at 100 recent runs. It is held in memory by default; configure `MIND_DB_PATH` to retain runs in a local SQLite database across process restarts.


### Compare response plans

Submit two to five bounded variants for the same scenario. The first variant is the baseline; every other variant includes deltas for peak risk, population exposure proxy, impacted assets, and modeled recovery time.

```json
{
  "scenario_id": "industrial_fire",
  "runs": [
    {"label": "Current plan", "response_delay_minutes": 60, "response_units": 3},
    {"label": "Earlier response", "response_delay_minutes": 0, "response_units": 3},
    {"label": "Higher capacity", "response_delay_minutes": 60, "response_units": 8}
  ]
}
```

```bash
curl -sS http://127.0.0.1:8080/api/simulations/compare \
  -H 'Content-Type: application/json' \
  -d '{"scenario_id":"industrial_fire","runs":[{"label":"Current","response_delay_minutes":60},{"label":"Earlier","response_delay_minutes":0}]}'
```

The comparison endpoint accepts at most five variants and does not add them to saved run history. It applies the same type, range, and horizon validation as a normal simulation. A delta is calculated against the first variant; unavailable recovery deltas are returned as `null`.

### Run traceability and CSV export

Every saved API run includes `run_metadata` with a generated run ID, UTC creation timestamp, engine version, deterministic flag, and SHA-256 input fingerprint. The fingerprint covers the normalized scenario definition (including its asset dependency graph), validated parameters, and engine version. It supports identifying equivalent inputs; it is not a cryptographic signature or a guarantee of model validity.

Download the run as a CSV file:

```bash
curl -fS http://127.0.0.1:8080/api/simulations/RUN_ID/export?format=csv -o mind-run.csv
```

The export has typed `record_type` rows for metadata, summary, timeline checkpoints, and asset outcomes. It is generated from the stored run record and does not create a server-side export file. Run IDs are generated by MIND; unknown or expired IDs return HTTP 404.

### Optional SQLite run history

By default, MIND keeps the latest 100 run records in process memory. To retain them across server restarts, set `MIND_DB_PATH` to a local SQLite file path. For Windows PowerShell:

```powershell
$env:MIND_DB_PATH = "data/mind-runs.sqlite3"
py -3 main.py serve
```

MIND creates the parent directory and database schema automatically. The database uses a versioned SQLite schema and keeps the newest 100 runs. Back up the database while the server is stopped, or use a SQLite-aware backup process. Protect the database and its backups with filesystem permissions; run records include scenario assumptions and generated results. This is local persistence, not multi-user access control, encryption at rest, or a shared multi-host database.

## Tests and development

Install the development linter, then run lint, bytecode, and test checks:

```bash
python -m pip install -r requirements-dev.txt
ruff check mind tests main.py
python -m compileall -q mind main.py tests
python -m unittest discover -s tests -v
```

Build and test the C++17 reference target:

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

GitHub Actions runs Ruff linting, compilation, unit/integration tests, and CLI smoke checks across Python 3.11, 3.12, and 3.13, plus the C++17 build and CTest. The project runtime has no third-party Python dependencies.

## Configuration

| Variable | Default | Description |
|---|---|---|
| `MIND_HOST` | `127.0.0.1` | Interface to bind. Keep loopback for single-user local operation. |
| `MIND_PORT` | `8080` | TCP port for the dashboard and API (`1`–`65535`). |
| `MIND_DB_PATH` | empty | Optional SQLite file path. Empty keeps process-local memory storage; set a path to persist the latest 100 runs across restarts. |

Do not expose the unauthenticated development API directly to the public internet. The Docker image binds inside the container on `0.0.0.0` so a container port can be published; place it behind a trusted TLS reverse proxy and an authentication/access-control layer before remote use.

## Container

Build and run locally:

```bash
docker build -t mind-incident-twin:local .
docker run --rm -p 127.0.0.1:8080:8080 -v mind-data:/data -e MIND_DB_PATH=/data/mind.sqlite3 mind-incident-twin:local
```

Then open [http://127.0.0.1:8080](http://127.0.0.1:8080). The image runs as a non-root user and includes a health check. The named volume stores SQLite data when `MIND_DB_PATH` is set. No live deployment is configured by this repository.

## Architecture and security

- [Architecture overview](docs/architecture.md)
- [Simulation model and assumptions](docs/model.md)
- [Security and safe operation](docs/security.md)
- [Deployment guide](docs/deployment.md)

The app uses the Python standard-library HTTP server and serves only three allow-listed static files. It sets a restrictive same-origin Content Security Policy, `X-Content-Type-Options`, frame, referrer, and permissions headers. It does not include authentication, persistence, external telemetry, external maps, or live incident feeds.

## Troubleshooting

**Port 8080 is already in use.** Set `MIND_PORT` to another available port or pass `--port` through your environment.

**The dashboard says the engine is unavailable.** Confirm the server process is still running and that the browser is using the same host and port printed by the CLI. Check `/api/health`.

**A simulation request is rejected.** Check the scenario ID, use a JSON object with `Content-Type: application/json`, remove unsupported fields, and keep all values within the documented ranges. The horizon must be a multiple of 15 minutes.

**A recovery time is shown as “Not reached”.** The modeled weighted asset impact did not fall to the low-impact threshold during the selected horizon. Increase the exercise horizon or compare different assumptions; do not interpret this as a real incident outcome.

**A previous run cannot be retrieved.** Run history is in process memory only. A server restart clears it, and older runs are removed after the 100-run limit is reached.

## Project status

See [PLAN.md](PLAN.md), [PROGRESS.md](PROGRESS.md), and [CHANGELOG.md](CHANGELOG.md) for delivery scope and current project status.
