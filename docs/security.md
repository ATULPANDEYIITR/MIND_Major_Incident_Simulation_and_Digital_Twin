# Security and safe operation

## Defaults

- The HTTP server binds to `127.0.0.1` unless `MIND_HOST` is explicitly set.
- Runtime dependencies are limited to the Python standard library.
- The server accepts JSON only for simulation requests and caps request bodies at 16 KiB.
- Request values are type- and range-checked; booleans are not accepted as integers.
- Static content is served from a fixed allow-list; URL paths are never joined to arbitrary filesystem paths.
- Responses include content-type, no-sniff, frame, referrer, and content-security headers.
- The built-in HTTP access logger is suppressed because its default output includes client IP addresses and full request targets.
- No credentials, user accounts, external telemetry, or third-party network calls are required.
- Run exports are generated in memory from a run ID created by the application; no user-supplied filename or filesystem path is accepted.
- Comparison requests use the same strict parameter validation, have a five-variant ceiling, and are bounded by the shared request-body limit.
- Run fingerprints are SHA-256 identifiers for reproducibility, not signatures or proof that a model is accurate.
- SQLite persistence is opt-in through `MIND_DB_PATH`; the database and its backups must be protected by the operating system and deployment owner.
- Stored run records may disclose exercise assumptions, scenario structure, timestamps, and modeled outputs. Do not store confidential operational details or personal data.

## Remote deployment

Loopback binding is a safe local default, not a complete remote-access security model. Before remote exposure, place the service behind an authenticated TLS reverse proxy, restrict network access, set operational logging and monitoring, and review the threat model for the deployment environment. Configure any reverse-proxy or platform logs under an approved privacy and retention policy. Do not expose the unauthenticated demo API directly to the public internet.

## Data handling

Simulation runs are held in memory by default and disappear when the process exits. When `MIND_DB_PATH` is configured, the latest 100 runs are stored in a local SQLite database and survive restarts. CSV exports contain scenario identifiers, model parameters, generated outcomes, timestamps, and run fingerprints. The application does not collect personal data. Do not enter names, personal records, exact sensitive infrastructure layouts, or confidential operational details into an exercise scenario.

## Safe-use boundary

MIND is a training and planning aid. It must not control equipment, dispatch resources, replace incident command, or be treated as a certified emergency-management, engineering, medical, or safety system.
