# Deployment guide

## Local workstation

Run `python main.py serve` and keep the default loopback binding. This is the preferred mode for a single facilitator or analyst.

## Container deployment

Build the included image and publish port 8080 only within a trusted network. The container process runs as UID/GID 10001, exposes a health endpoint at `/api/health`, and provides a writable `/data` volume for optional SQLite storage.

For durable local container history, mount a named volume and set `MIND_DB_PATH`:

```bash
docker run --rm -p 127.0.0.1:8080:8080 \\
  -v mind-data:/data \\
  -e MIND_DB_PATH=/data/mind.sqlite3 \\
  mind-incident-twin:local
```

The named volume must be backed up and access-controlled by the host operator. SQLite persistence is intended for a single application host; it does not provide shared multi-host coordination or user authorization.

Before any remote deployment:

1. Put the container behind an authenticated TLS reverse proxy.
2. Restrict ingress to approved users and networks.
3. Review retention and logging requirements for the exercise environment.
4. Avoid entering sensitive facility layouts, personal data, or confidential operational information.
5. Test the exact image and configuration in a non-production environment.

The app has no built-in authentication, multi-host coordination, or production observability. SQLite persistence is optional and single-host only. Do not directly expose it to the public internet. No cloud provider, account, domain, secret, or paid resource is assumed or provisioned by this repository.
