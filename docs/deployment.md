# Deployment runbook

RecallTrace is a research prototype with a production-shaped deployment path.
This page describes the supported way to run it, what the application enforces,
how to back it up and restore it, and what is still missing.

> Scope: a single-host, single-tenant deployment with synthetic data. See
> [security.md](security.md) for the threat model and residual risks.

## What ships

| Artifact | Purpose |
| --- | --- |
| `Dockerfile` | Non-root, single-purpose API image with a health check. |
| `docker-compose.yml` | API plus optional `llm` (Ollama) and `tls` (Caddy) profiles. |
| `.env.example` | Every supported setting, with generation commands. |
| `deploy/Caddyfile` | TLS termination and forwarded-proto example. |
| `deploy/recalltrace.service` | Hardened systemd unit for a non-container host. |
| `scripts/preflight.py` | Repo wrapper for `recalltrace-preflight`. |
| `scripts/backup_database.py` | Repo wrapper for `recalltrace-backup`. |
| `scripts/restore_database.py` | Repo wrapper for `recalltrace-restore`. |
| `recalltrace-preflight` / `-backup` / `-restore` | Installed console scripts; these are what the image contains. |

## Quick start (container)

```powershell
Copy-Item .env.example .env
# Edit .env: set RECALLTRACE_API_KEYS and RECALLTRACE_ALLOWED_HOSTS.
docker compose up --build
```

Because the image sets `RECALLTRACE_ENV=production`, the API **will not start**
until authentication, HTTPS enforcement, HSTS, a host allowlist, and a request
limit are configured. That is the intended fail-closed behaviour. To inspect the
findings before starting, run the installed console script inside the compose
image:

```powershell
docker compose run --rm --no-deps api recalltrace-preflight
```

Run the optional local model runtime when you need live-agent endpoints:

```powershell
docker compose --profile llm up -d
docker compose exec ollama ollama pull granite4.2:8b
```

Run the optional TLS proxy after replacing the hostname in
`deploy/Caddyfile` and pointing DNS at the host:

```powershell
docker compose --profile tls up -d
```

Without the `tls` profile, bind the API to loopback only (the default compose
port binding does this) and terminate TLS elsewhere. Until a TLS proxy is in
front, a direct `http://127.0.0.1:8000` request returns `426`, and a `Host` not
in `RECALLTRACE_ALLOWED_HOSTS` returns `400`; both are the intended controls, not
a broken start.

## Required production settings

`RECALLTRACE_ENV=production` turns these preflight findings into startup errors:

| Setting | Why it is required |
| --- | --- |
| `RECALLTRACE_API_KEYS` or `RECALLTRACE_API_KEY` | No anonymous access. |
| `RECALLTRACE_REQUIRE_HTTPS=true` | Rejects plaintext requests with `426`. |
| `RECALLTRACE_HSTS_SECONDS>0` | Sends HSTS on HTTPS responses. |
| `RECALLTRACE_ALLOWED_HOSTS` | Rejects unexpected `Host` headers. |
| `RECALLTRACE_RATE_LIMIT>0` | Bounds request volume per client. |

Warnings (not fatal) cover a per-process limiter, plaintext key material, the
default database path, an unrestricted proxy list, and a missing build SHA.
Unknown rate-limit backend names and malformed Redis URLs are errors. Run the
preflight in CI before promoting an image. For the Redis backend, install the
optional dependency with `pip install 'recalltrace[redis]'` and set
`RECALLTRACE_REDIS_URL` (default `redis://127.0.0.1:6379/0`).

Both the shipped image and the systemd unit pass `--no-proxy-headers`. Leave
Uvicorn's own proxy-header rewriting off: the application applies
`RECALLTRACE_TRUSTED_PROXIES` itself, and a second, earlier rewrite would let a
direct client spoof the scheme.

## Health and probes

| Endpoint | Auth | Dependencies | Use |
| --- | --- | --- | --- |
| `GET /health` | probe-exempt | none | Liveness. |
| `GET /health/live` | probe-exempt | none | Container health check. |
| `GET /health/version` | probe-exempt | none | Build SHA, version, environment. |
| `GET /health/ready` | probe-exempt | SQLite + Ollama + model | Readiness; `503` when a dependency is down. |

Probe paths bypass authentication and rate limiting by design. They do not
expose data or secrets. Production mode also disables `/docs`, `/redoc`, and
`/openapi.json` so the full schema surface is not published.

## Backups

Backups use SQLite's online backup API, so they are consistent while the API is
running. Each backup gets a SHA-256 digest and a JSON manifest.

```powershell
python -m scripts.backup_database `
  --source data/recalltrace.db `
  --destination backups/recalltrace-2026-12-03.db
```

The manifest is written to `<destination>.manifest.json`. Verify without
restoring:

```powershell
python -c "from recalltrace.ops.backup import verify_backup; print(verify_backup('backups/recalltrace-2026-12-03.db'))"
```

Schedule backups outside the app (cron, Task Scheduler, a volume snapshot) and
copy them off the host. A backup on the same disk is not a backup.

## Restore

Stop the API first. Restoring over an existing database requires `--force` and
writes a timestamped `pre-restore` safety copy.

```powershell
python -m scripts.restore_database `
  --backup backups/recalltrace-2026-12-03.db `
  --target data/recalltrace.db `
  --force
```

Then start the API. It reapplies SQLite WAL settings and runs the ordered
migrations. Restore verifies the backup digest, runs `PRAGMA integrity_check`
on the backup and the restored file, and removes stale `-wal`/`-shm` sidecars.

The restored file's digest can differ from the backup digest because journal
mode and page layout are reapplied. Compare the manifest digest to the backup
you intended to use; rely on `integrity_check` for the restore result.

## Upgrade and rollback

1. Take a backup and record its digest.
2. Build the new image tagged with the build SHA.
3. Run `scripts.preflight` against the new environment.
4. Start one instance; confirm `/health/live`, `/health/version`, and
   `/health/ready`.
5. Keep the previous image tag. Roll back by starting that tag; roll the
   database back only from a verified backup.

Migrations are forward-only and refuse to start against a newer schema. There is
no destructive downgrade.

## Scale and resources

- SQLite with WAL is the only supported store. Run **one writer**; readers can
  continue during a write.
- Multiple workers on one host must share the limiter:
  `RECALLTRACE_RATE_LIMIT_BACKEND=sqlite`.
- For multiple machines, use an external Redis and
  `RECALLTRACE_RATE_LIMIT_BACKEND=redis` with `RECALLTRACE_REDIS_URL`. The
  optional compose profile starts a local Redis only for development.
- The default limiter is per process; SQLite is per host; Redis is cluster-wide
  only when every instance points at the same Redis service.
- A small deployment fits in 1 CPU / 512 MB. Live Ollama inference needs its own
  memory budget; the compose file reserves 1 GB for the API and does not cap the
  model runtime.
- Set `RECALLTRACE_MAX_REQUEST_BYTES` and keep the reverse proxy's own body cap.

## Observability

Set `RECALLTRACE_LOG_FORMAT=json` (already set in the image) and
`RECALLTRACE_LOG_LEVEL`. Every request and security rejection is one JSON line
with `request_id`, `principal`, `method`, `path`, `status`, and `duration_ms`.

`X-Request-ID` is echoed only when it matches `[A-Za-z0-9._-]{1,64}`; otherwise
the API generates one. Correlate reverse-proxy logs with that value.

There is no metrics endpoint and no tamper-evident audit store. Ship logs to
your collector and treat them as best-effort evidence.

## Verification performed

- `docker compose config` validates the compose file.
- `python -m scripts.preflight` returns non-zero for an unconfigured production
  environment and zero for a fully configured one (covered by tests).
- Backup, verification, digest mismatch, corrupt file, and restore round-trip
  are covered by tests.
- The image builds locally; an unconfigured container fails preflight, and a
  configured container passes `/health/live`, `/health/version`, strict
  preflight, HTTPS/key rejection, and the direct-admin-write `403` check.
- Redis and SQLite limiter tests both pass locally.

**Not verified on the development machine:** the Caddyfile/systemd unit were not
executed on Linux, and no public HTTPS deployment or multi-machine Redis run has
been observed. The `container` CI job repeats the image and security smoke test.

## Non-container host

Use `deploy/recalltrace.service` with a dedicated `recalltrace` user, a venv at
`/opt/recalltrace/.venv`, secrets in `/etc/recalltrace/recalltrace.env` (mode
0600), and state in `/var/lib/recalltrace`. Put nginx, Caddy, or a load balancer
in front of `127.0.0.1:8000`.

## Residual gaps

- No identity provider, MFA, session revocation, or per-tenant isolation.
- No encryption at rest; the SQLite file and logs are plaintext on the volume.
- Cross-machine rate limiting requires an external Redis service; there is no
  shared cache and no automatic Redis failover.
- No observed HTTPS deployment on a public hostname or a second-machine run.
- No independent security review or penetration test.
