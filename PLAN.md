# MIND delivery plan

## Product definition

MIND (Major Incident Simulation and Digital Twin) is a local-first training and planning application. It models a simplified network of dependent critical assets, runs repeatable what-if scenarios, and presents transparent impact and recovery indicators. It is a decision-support and exercise tool, not a certified engineering model, emergency dispatch system, or substitute for incident command and local procedures.

## Definition of done

- [ ] A documented, dependency-free Python application starts from the README instructions.
- [ ] A scenario catalogue describes generic, editable incident exercises and connected assets.
- [ ] The simulation engine validates inputs and produces deterministic, explainable time-series and asset-impact results.
- [ ] A documented HTTP API exposes health, scenario, and simulation endpoints with bounded input handling.
- [ ] A responsive, keyboard-accessible dashboard supports scenario selection and simulation runs without external CDNs.
- [ ] Unit and HTTP integration tests cover normal operation, invalid input, limits, and important edge cases.
- [ ] The C++17 target builds cleanly and has a CTest smoke test.
- [ ] CI runs Python tests/compile checks and the C++ build/test on supported runners.
- [ ] Security defaults, container configuration, environment examples, and troubleshooting guidance are documented.
- [ ] README, CHANGELOG, .env.example, .gitignore, PROGRESS, and architecture/model/security docs are current.
- [ ] A clean-checkout verification is completed and a release is tagged when the available tooling permits.

## Prioritized milestones

1. **Foundation and model contract**: document scope, architecture, simulation assumptions, and safe-use boundaries.
2. **Simulation core**: implement typed scenario models, deterministic propagation, validation, and CLI workflows.
3. **Application layer**: add a hardened standard-library HTTP server and responsive dashboard.
4. **Quality and delivery**: add unit/integration tests, CMake/CTest checks, CI, container build, and complete documentation.
5. **Verification and release**: run a fresh-checkout build/test, inspect workflow results, and publish a release/tag if supported.

## Engineering decisions

- Python standard library only for the runtime: the app remains portable and requires no package download to run.
- C++17 remains a separately buildable reference/smoke target to preserve the existing project entry point.
- No external maps, telemetry, real-time feeds, or third-party browser assets are assumed.
- Scenario results are deterministic for a given input. Every metric is an illustrative model output, not an operational forecast.
- The server binds to loopback by default; network exposure requires an explicit host change and appropriate deployment controls.
