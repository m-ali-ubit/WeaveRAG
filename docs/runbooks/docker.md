# Running every service in Docker

Prerequisites: Docker Engine or Docker Desktop with Compose v2 and BuildKit. Host Python, Node, PostgreSQL and Redis are unnecessary. If your terminal is inside Flatpak VS Code, Docker may exist only on the host. Use a host terminal or run `make DOCKER='flatpak-spawn --host docker' docker-up` (and the same override for other Docker targets). No global PATH or Flatpak permission changes are required. Run commands from the repository root.

```sh
make docker-up
```

This generates a private `deploy/.env` on first use, validates Compose, builds images, runs migrations and waits for services. Open **http://localhost:8080** (use localhost because it is the configured CSRF origin).

| Container | Responsibility | Storage / exposure |
|---|---|---|
| web | Built React assets and nginx API/SSE proxy | Only published port: loopback 8080 |
| api | FastAPI serving | Private network; read-only image |
| migrate | Alembic upgrade, then successful exit | Runs after database readiness |
| db | PostgreSQL 17 with pgvector | `postgres_data` named volume; no host port |
| redis | Celery broker with AOF persistence | `redis_data` named volume; no host port |
| worker | Execute queued ingestion and outbox dispatch tasks | Private network; read-only image |
| scheduler | Celery beat schedules outbox dispatch every five seconds | Ephemeral schedule in `/tmp` |

Application services share one multi-stage Python image without pytest/Ruff. The frontend image contains compiled assets and nginx, with no Node runtime. Application containers run non-root with dropped capabilities and bounded writable temporary storage. Database/Redis official entrypoints retain their standard initialization/user-switching behavior. Container logs are rotated. Compose waits for healthy dependencies and successful migration completion.

```sh
make docker-smoke  # Runs inside api; checks proxy, login, queued sync, SSE and citation
make docker-ps
make docker-logs
make docker-down  # Preserves both data volumes
```

The smoke check uses synthetic Alice data, queues a real sync, and waits for beat → Redis → worker completion. It deliberately avoids the synchronous demo job endpoint. It consumes SSE incrementally and creates/deletes its own conversation. The fast synthetic provider does not establish streaming latency or proxy timing guarantees. Run it on the development stack only.

Rebuild code changes with `make docker-up`. The API proxy resolves Docker DNS periodically, so a replaced API container does not require an nginx restart. Worker ping checks responsiveness; scheduler health checks process liveness, while the smoke test proves actual scheduled work. Docker restart policies recover exited services; an unhealthy flag alone does not restart a container.

Credentials are generated once and never overwritten. Keep `deploy/.env` private; the password must be alphanumeric because it is embedded in a database URL. Changing it after database initialization does not change the existing PostgreSQL role password. Rotate the role explicitly and update configuration together. Do not share rendered `docker compose config` output; it contains runtime credentials. Use `make docker-config` for quiet validation.

To erase disposable development data deliberately:

```sh
docker compose --env-file deploy/.env -f deploy/compose.yaml down --volumes
```

This deletes both named volumes. Ordinary `make docker-down` preserves data. Volume backups and production recovery remain separate acceptance work.

CI builds/starts the stack, runs the smoke test twice including API replacement, scans application images with Trivy, and cleans up disposable CI volumes. The Python build backend is constrained to setuptools 80.9.0. Image tags are explicit but not digest-locked; update tags and review scan results regularly. Registry vulnerability scanning and successful container execution cannot be inferred from local static checks.

The application remains a local synthetic development demo. Production serving is still gated by backend configuration pending real identity/source/provider acceptance. No production credential manager, connector egress or public deployment is enabled by this stack.
