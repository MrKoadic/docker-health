docker-health
=============

A small, read-only terminal utility for Docker container state, configured health checks, CPU usage, and memory usage. Produces a readable table or machine-readable JSON without an SDK dependency.

Requirements
------------

Python 3.11 or newer, the Docker CLI on PATH, and access to a running Docker daemon through your selected Docker context. Docker Desktop works when its daemon is available.

Installation
------------

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install .
docker-health --help
```

Usage
-----

```sh
docker-health
docker-health --format json
docker-health --watch --interval 5
docker-health --watch --format json --interval 10 > snapshots.jsonl
```

One-shot mode lists all containers, including stopped containers. Watch mode appends a new snapshot after each collection and interval. JSON watch output is one complete JSON object per line. Stop watching with Ctrl+C. The interval must be at least 0.1 seconds; collection time is additional.

The table shows container name, state, health, CPU percentage, memory usage and memory percentage. A container without a configured Docker health check says `not configured`; this does not assert application health. Stopped containers have no resource values. Missing resource values are `N/A` in the terminal and null in JSON. CPU percentage can exceed 100% on multicore systems. Memory values are Docker's reported values, including its platform-specific accounting.

JSON includes `schema_version: 1` and a `containers` array with full container IDs. Values are snapshots rather than continuous metrics. Container changes between Docker commands can fail a snapshot; rerun the command or restart watch mode. No containers is a successful empty result.

Operation and security
----------------------

The program invokes `docker ps`, `docker inspect`, and `docker stats --no-stream` with explicit arguments and no shell. Each Docker invocation has a ten-second timeout. It never starts, stops, updates, or removes containers. It reads state and resource metrics only, and reports do not include environment variables, mounts, or container logs.

Access to the Docker socket or daemon generally grants substantial privileges. Use an existing approved Docker context and do not expose an unauthenticated daemon to enable this utility. It inherits the current Docker CLI configuration, including remote contexts. Avoid running it with elevated privileges merely to suppress a connection error. Reports contain container names and IDs, so review them before sharing.

Exit codes are 0 for a collected snapshot or interrupted watch, 1 for Docker or output errors, 2 for invalid options, and 130 for an interrupted one-shot collection. Unhealthy containers are reported as data and do not change the exit code. This utility is an inspection tool, not a deployment readiness gate.

Development
-----------

```sh
python -m pip install -e '.[dev]'
python -m pytest
python -m ruff check .
python -m build
```

Tests isolate subprocess calls and exercise CLI behavior without requiring a Docker daemon. Coverage must remain at least 80%. These tests do not establish compatibility with every Docker version or a live daemon.

License
-------

MIT. See LICENSE. Contribution guidelines, security reporting, and community standards are in CONTRIBUTING.md, SECURITY.md, and CODE_OF_CONDUCT.md.
