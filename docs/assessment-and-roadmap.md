# Repository Assessment and Development Roadmap

**Assessment date:** 2026-12-28  
**Assessed ref:** `main` at `b4670768e1a512af2f64ed285ceb87ac6796fe22`  
**Review boundary:** Pull request #1 (`feature/exercise-comparison-and-audit-exports`) remains open and is not included in the assessed `main` snapshot.

## Executive assessment

MIND is a small, coherent, local-first incident-exercise application, not yet a production multi-user platform. Its strongest foundations are a deterministic and bounded simulation model, immutable domain objects, a strict acyclic asset-dependency graph, a loopback-first HTTP server, an allow-listed static asset surface, and a green Python/C++ CI baseline.

The current implementation deliberately avoids external runtime dependencies and live integrations. That is appropriate for a portable exercise tool. The next engineering stage should preserve this simplicity while adding validated custom scenario authoring, graph diagnostics, durable run storage, an explicit API contract, and stronger operational controls. Authentication, user accounts, live emergency feeds, and real-world response recommendations should not be bolted on casually: they need a separately reviewed threat model, governance, and a clear safe-use boundary.

## 1. Scope inspected

The recursive Git tree for `main` contained **37 entries** (files and directories), with no truncation. The reviewed areas were:

| Area | Files / implementation | Assessment |
|---|---|---|
| Domain model | `mind/models.py` | Frozen dataclasses, bounded numeric values, identifier checks, dependency-reference checks, and DAG cycle rejection. |
| Scenario catalogue | `mind/catalog.py` | Three built-in generic scenarios, defined in Python. No custom scenario import path exists on `main`. |
| Simulation engine | `mind/engine.py` | Deterministic 15-minute time-step model, bounded response assumptions, dependency propagation, weighted impact, and illustrative recovery signal. |
| HTTP service | `mind/server.py` | Python standard-library `ThreadingHTTPServer`; bounded JSON request bodies, fixed routes, in-memory run history, same-origin static assets, security headers, and suppressed default access logs. |
| User interface | `mind/static/index.html`, `app.js`, `styles.css` | Responsive vanilla JavaScript dashboard with scenario selection, model assumptions, trajectory chart, asset ranking, and checkpoints. |
| CLI | `mind/cli.py`, `main.py` | Serve, list scenarios, and simulate built-in scenarios. |
| C++ reference | `main.cpp`, `CMakeLists.txt` | Independent C++17 weighted-risk reference calculation and CTest self-test. |
| Quality | `tests/test_engine.py`, `tests/test_server.py`, `.github/workflows/ci.yml` | 16 unittest cases on `main`; Ruff, compileall, Python 3.11–3.13 test matrix, CLI smoke checks, CMake build, and CTest. |
| Packaging / deployment | `pyproject.toml`, requirements files, `Dockerfile`, `.dockerignore` | Standard-library runtime, Ruff development dependency, non-root Docker user, health check, and loopback-first workstation use. |
| Documentation | `README.md`, `PLAN.md`, `PROGRESS.md`, `CHANGELOG.md`, `docs/*.md` | Product, architecture, model, security, and deployment guidance exists. |

The repository is approximately 134 KiB according to GitHub repository metadata. The default branch is `main`; the connected account has administrator and push permissions. The visible branches at assessment time are `main`, `backup-before-agent`, and `feature/exercise-comparison-and-audit-exports`. All three were reported as unprotected by the branch listing.

## 2. Existing capabilities

1. Three notional exercises: industrial fire, urban flood disruption, and regional utility outage.
2. Immutable scenario and asset types with validation of ranges, identifiers, references, duplicate dependencies, and graph acyclicity.
3. Deterministic simulation with a fixed 15-minute timestep and a bounded 60–720 minute horizon.
4. Abstract response delay, response capacity, and incident intensity assumptions.
5. Criticality-weighted asset impact, asset outcome ranking, impact trajectory, and an illustrative population-exposure proxy.
6. Local HTTP health, catalogue, simulation-creation, and in-memory run-retrieval endpoints.
7. Responsive browser dashboard and terminal CLI.
8. C++17 reference risk calculation with a smoke self-test.
9. Python unit and HTTP integration tests; GitHub Actions CI across three Python versions and a C++ build/test job.
10. Docker image configured to run as a non-root user with a health check.
11. Security headers, JSON body-size limit, static asset allow-list, loopback default binding, and privacy-conscious suppression of default request logging.
12. Explicit model, deployment, and safe-use documentation.

## 3. Gaps and engineering risks

### Product and architecture
- The scenario catalogue is code-defined; scenario authors cannot validate and run a custom scenario from a documented file format.
- Graph topology is validated, but there is no reusable dependency-analysis service for depth, downstream reach, or structural bottleneck inspection.
- The HTTP layer, validation, and process-local storage are concentrated in one server module.
- There is no formal API schema, version prefix, compatibility policy, or generated client contract.
- The dashboard has no automated browser-level behavior test; current `main` CI does not check JavaScript syntax. PR #1 proposes that syntax check, and its latest observed workflow run succeeded.

### Data and traceability
- Simulation run history is in process memory, limited to 100 entries, and disappears on restart.
- There is no database adapter, schema migration mechanism, retention policy, backup/restore procedure, or multi-process coordination.
- The open PR #1 proposes run fingerprints, comparisons, and CSV export. Those changes are on its feature branch and are **not part of the assessed `main` snapshot**.

### Security and operations
- The API has no authentication, authorization, tenant separation, or rate limiting. It must remain local or be protected by a separately configured authenticated TLS gateway.
- There is no structured operational event log, metrics endpoint, readiness/liveness distinction, or deployment-specific monitoring.
- The repository has no automated dependency vulnerability scan, container image scan, SBOM generation, or secret scanning workflow visible in the inspected tree. The absence of a scanner means dependency vulnerability status is **not established**; it does not mean the project is vulnerability-free.
- The Docker base image uses a floating `python:3.12-slim` tag. Image provenance and digest pinning are not configured.
- No production hosting target or live deployment was found in the repository documentation.

### Quality and delivery
- Unit and HTTP integration tests exist, but there is no measured coverage threshold, property-based test suite, API contract test, frontend interaction test, or load test.
- Python typing is used selectively; there is no configured static type-checking job.
- The C++ executable is explicitly a reference calculation, not a second implementation of the full Python simulator.

## 4. Verification observed during assessment

| Check | Observed result |
|---|---|
| Latest `main` CI run | Success on commit `b4670768e1a512af2f64ed285ceb87ac6796fe22`. |
| Latest PR #1 CI run | Success on head `e554f29310112fd5687bf69f4037c6c0dadd9e9a`. |
| Earlier PR #1 CI attempts | Two earlier runs failed before the latest successful run; the final run is green. |
| Main branch tests | 16 unittest methods are present in the inspected test files. |
| Docker image build | Not claimed as verified in this assessment. |
| Live deployment | No deployment configured or verified. |
| Dependency vulnerability status | Not established; no scanner was found in the inspected workflow. |

GitHub workflow results are the source of truth for hosted validation. No local checkout was available through the connected GitHub interface, so this assessment does not claim a fresh local execution of the test suite.

## 5. Prioritized development roadmap

The roadmap is grounded in the current architecture and avoids introducing live incident control or unverified external integrations.

| Priority | Area | Development opportunity | Acceptance evidence |
|---|---|---|---|
| P0 | Scenario authoring | Strict, versioned JSON scenario loader with duplicate-key, size, field, type, and graph validation. | Valid custom file loads; malformed, oversized, cyclic, or unknown-field files fail safely. |
| P0 | CLI | Run and validate custom scenario files without changing built-in scenario behavior. | CLI smoke tests and unit tests. |
| P0 | Graph intelligence | Reusable dependency topology analysis: depth, direct/transitive dependants, roots, leaves, and structural bottleneck candidates. | Deterministic output and DAG-focused tests. |
| P0 | Documentation | Document scenario format, authoring workflow, model constraints, and safe-use limits. | Runnable commands and complete field reference. |
| P1 | Persistence | SQLite run repository with bounded retention and an explicit storage interface. | Restart persistence, integrity checks, concurrency tests, and migration tests. |
| P1 | Auditability | Append-only run event metadata and stable input/model provenance. | Reproducible fingerprints and export traceability. |
| P1 | API contract | OpenAPI document, request/response examples, and contract tests. | API schema validates against actual handlers. |
| P1 | API evolution | Versioned API namespace and consistent error response contract. | Compatibility tests for current clients. |
| P1 | Server architecture | Extract route handlers, request parsing, and storage behind small service boundaries. | Existing endpoint behavior retained by integration tests. |
| P1 | Reliability | Request timeouts, bounded concurrency, graceful shutdown, and consistent error handling. | Stress and shutdown tests. |
| P1 | Security | Optional reverse-proxy identity integration guidance and explicit trusted-proxy configuration. | No insecure trust of client-supplied identity headers by default. |
| P1 | Security | Add dependency and secret scanning to CI. | Findings are visible and builds fail on defined high-confidence rules. |
| P1 | Operations | Structured health/readiness details and privacy-aware operational logs. | Tests verify no sensitive query or client metadata leakage. |
| P2 | Frontend | Accessible dependency-network explorer and graph-analysis panel. | Keyboard, reduced-motion, and browser interaction checks. |
| P2 | Frontend | Scenario import/validation workflow with clear field-level errors. | Browser tests for valid and invalid scenarios. |
| P2 | Analytics | Scenario sensitivity profiles and comparison visualizations. | Reproducible calculations and CSV/JSON exports. |
| P2 | Reporting | Versioned JSON export plus printable exercise report. | Export round-trip and output escaping tests. |
| P2 | Data governance | Retention settings, deletion workflow, backup/restore runbook. | Documented and tested lifecycle behavior. |
| P2 | Performance | Benchmark worst-case graph sizes and maximum simulation horizons. | Repeatable benchmark baseline without misleading real-time claims. |
| P2 | Quality | Coverage reporting and a coverage floor; static type checks. | CI-enforced thresholds. |
| P2 | Quality | Property-based or generated boundary tests using deterministic standard-library generators initially. | Parameter and graph invariants checked over many inputs. |
| P2 | C++ reference | Cross-language golden test vectors for the explicitly shared weighted-risk calculation. | Python/C++ agree on the same documented vectors. |
| P2 | DevOps | Container image scanning, SBOM, digest-pinned base image update process. | Build artifacts and scan report attached to CI. |
| P2 | DevOps | Deployment profiles for local, internal-network, and externally proxied operation. | Configuration matrix and security gates documented. |

### Milestone sequence

1. **Scenario authoring foundation:** JSON loader, CLI validation/simulation, strict tests, and author documentation.
2. **Graph intelligence:** standalone analysis service, CLI diagnostics, and topology tests.
3. **Run persistence:** SQLite repository, schema versioning, retention, and restart-safe retrieval.
4. **Service/API hardening:** refactor boundaries, API contract, error consistency, concurrency controls, and observability.
5. **Dashboard expansion:** network explorer, import/validation flow, browser tests, and accessibility checks.
6. **Release engineering:** dependency/security scans, container supply-chain checks, backup/restore, and deployment runbooks.

## 6. Guardrails

- Preserve the current deterministic engine and built-in scenarios.
- Keep model outputs illustrative; never present them as incident forecasts, staffing instructions, dispatch decisions, or safety thresholds.
- Do not introduce live emergency data feeds, equipment control, dispatch, or operational response recommendations.
- Keep local-only behavior as the default. Remote access must require an independently reviewed authentication and network-control layer.
- Do not add databases, UI frameworks, or runtime packages without a demonstrated need.
- Keep PR #1 independent and do not merge or rewrite it as part of this development branch.
- Record test outcomes only after hosted or local execution actually confirms them.
