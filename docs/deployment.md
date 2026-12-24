# Deployment guide

## Local workstation

Run `python main.py serve` and keep the default loopback binding. This is the preferred mode for a single facilitator or analyst.

## Container deployment

Build the included image and publish port 8080 only within a trusted network. The container process runs as UID/GID 10001 and exposes a readiness endpoint at `/api/health`.

Before any remote deployment:

1. Put the container behind an authenticated TLS reverse proxy.
2. Restrict ingress to approved users and networks.
3. Review retention and logging requirements for the exercise environment.
4. Avoid entering sensitive facility layouts, personal data, or confidential operational information.
5. Test the exact image and configuration in a non-production environment.

The app has no built-in authentication, persistent storage, horizontal coordination, or production observability. Do not directly expose it to the public internet. No cloud provider, account, domain, secret, or paid resource is assumed or provisioned by this repository.
