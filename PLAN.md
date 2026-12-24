# MIND delivery plan

## Product definition

MIND (Major Incident Simulation and Digital Twin) is a local-first training and planning application. It models a simplified network of dependent critical assets, runs repeatable what-if scenarios, and presents transparent impact and recovery indicators. It is a decision-support and exercise tool, not a certified engineering model, emergency dispatch system, or substitute for incident command and local procedures.

## Definition of done

- [x] A documented, dependency-free Python application starts from the README instructions.
- [x] A built-in catalogue describes generic incident exercises and connected critical assets.
- [x] The simulation engine validates inputs and produces deterministic, explainable time-series and asset-impact results.
- [x] A documented HTTP API exposes health, scenario, and simulation endpoints with bounded input handling.
- [x] A responsive, keyboard-accessible dashboard supports scenario selection and simulation runs without external CDNs.
- [x] Unit and HTTP integration tests cover normal operation, invalid input, limits, and important edge cases.
- [x] The C++17 target builds cleanly and has a CTest smoke test.
- [x] CI runs linting, tests, CLI checks, and the C++ build/test on supported Python versions.
- [x] Security defaults, container configuration, environment examples, and troubleshooting guidance are documented.
- [x] README, CHANGELOG, .env.example, .gitignore, PROGRESS, and architecture/model/security/deployment docs are current.
- [x] A clean GitHub Actions checkout completed compilation, tests, CLI checks, and C++ build/test.
- [ ] Create the requested `backup-before-agent` annotated tag and a release when tag/release creation is available through the connected GitHub tooling.

## Prioritized milestones

1. **Foundation and model contract**: completed. Scope, architecture, simulation assumptions, and safe-use boundaries are documented.
2. **Simulation core**: completed. Validated models, deterministic propagation, three generic scenarios, CLI workflows, and C++17 smoke target are implemented.
3. **Application layer**: completed. A bounded HTTP API and responsive dashboard are implemented.
4. **Quality and delivery**: completed in code. Unit/integration tests, CMake/CTest checks, CI, container configuration, and documentation are in place.
5. **Verification and release**: CI passed on Python 3.11, 3.12, and 3.13 and on C++17. A local fresh clone and Docker image build remain blocked by the execution environment. The connected GitHub tools do not expose tag/release creation.

## Engineering decisions

- Python standard library only for runtime behavior; the linter is a development-only tool.
- C++17 remains a separately buildable reference/smoke target to preserve the existing project entry point.
- No external maps, telemetry, real-time feeds, or third-party browser assets are assumed.
- Scenario results are deterministic for a given input. Every metric is an illustrative model output, not an operational forecast.
- The server binds to loopback by default; network exposure requires an explicit host change and appropriate deployment controls.
- Run history is intentionally in memory and capped at 100 entries; no database or paid service is required.
