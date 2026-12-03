# Day 55 — Deployment path and operational preflight

This addresses production deployment readiness, the second-weakest assessed
dimension. The goal is a real, testable deployment path with disclosed gaps, not
a production certification.

## What changed

1. **Container image** (`Dockerfile`)
   - `python:3.11-slim-bookworm`, packaged install (`pip install .`), no source
     tree on `PYTHONPATH`.
   - Unprivileged UID/GID 10001, `/data` as the only application write path.
   - `RECALLTRACE_ENV=production` baked in, so an unconfigured `docker run` fails
     closed.
   - Liveness `HEALTHCHECK`, `--no-access-log`, and `--no-proxy-headers` (the
     application enforces forwarded-header trust itself).
2. **Compose stack** (`docker-compose.yml`)
   - `api` with a read-only root filesystem, `no-new-privileges`, all
     capabilities dropped, tmpfs `/tmp`, named data volume, health check, and
     resource limits.
   - Optional `llm` profile for Ollama and `tls` profile for Caddy.
3. **Reverse proxy and service manager**
   - `deploy/Caddyfile` terminates TLS, forwards `X-Forwarded-Proto`, emits HSTS,
     and logs JSON.
   - `deploy/recalltrace.service` is a hardened systemd unit (non-root,
     `ProtectSystem=strict`, empty capability set, `StateDirectory`).
4. **Fail-closed preflight** (`recalltrace.ops.config`)
   - Under `RECALLTRACE_ENV=production`, startup raises unless auth, HTTPS, HSTS,
     a host allowlist, and a rate limit are configured.
   - `recalltrace-preflight` prints the same findings as text or JSON; `--strict`
     fails on warnings.
5. **Backup and restore** (`recalltrace.ops.backup`)
   - Online `sqlite3.backup()` snapshot, `PRAGMA integrity_check`, SHA-256
     manifest, schema revision.
   - Restore verifies the digest, refuses to overwrite without `--force`, writes
     a timestamped pre-restore safety copy, reapplies WAL, and removes stale
     `-wal`/`-shm` sidecars.
6. **Operational metadata and logging**
   - `/health/live` (no dependencies) and `/health/version` (environment, build
     SHA, build time).
   - `RECALLTRACE_LOG_FORMAT=json` wraps structured request/security events in a
     timestamp/level envelope.
   - `RECALLTRACE_SCENARIO_DIRECTORY` and `RECALLTRACE_AUDIT_PATH` overrides make
     an installed wheel independent of the source layout.
7. **Installable ops entry points**
   - `recalltrace-preflight`, `recalltrace-backup`, `recalltrace-restore` from
     `pyproject.toml`, so the container image does not need `scripts/`.
8. **Forwarded-header trust is explicit**
   - `RECALLTRACE_TRUSTED_PROXIES` accepts IPs/CIDRs. When set, only those peers
     may supply `X-Forwarded-Proto`/`X-Forwarded-For`, so a direct client cannot
     spoof HTTPS or its rate-limit identity.
   - An empty list is a preflight warning; a malformed list is an error and the
     request path fails closed to untrusted.
   - The container and systemd commands pass `--no-proxy-headers`, because
     Uvicorn's own earlier rewrite would otherwise bypass this check. This was
     found by testing, not assumed.

## Verification

Environment: Windows, Python 3.11, local SQLite.

| Check | Result |
| --- | --- |
| Full backend suite | **441 passed** (up from 417) |
| `pip check` | No broken requirements |
| `docker compose config` | Valid |
| Production startup with no controls | Failed closed with `DeploymentConfigurationError` naming `auth_missing`, `https_not_required`, `hsts_disabled`, `host_allowlist_missing`, `rate_limit_disabled` |
| Configured production run | Started; `/health/live` 200, `/health/version` reported `environment=production`, `build_sha=local-test` |
| Plain HTTP request | `426` |
| Wrong bearer key over forwarded HTTPS | `401` |
| Correct bearer key over forwarded HTTPS | `/scenarios` 200, `/memories` 200 |
| Untrusted forwarded header | Ignored: `X-Forwarded-Proto: https` from an untrusted peer returned `426` |
| Trusted forwarded header | Same request from a peer in `RECALLTRACE_TRUSTED_PROXIES` returned `200` |
| JSON logs | One parsed JSON object per request and rejection |
| Backup CLI | Manifest with SHA-256, schema 1, `integrity_check=ok` |
| Restore CLI | Integrity ok; restored file digest recorded separately |
| Backup/restore tests | Round-trip, overwrite refusal, digest mismatch, corrupt file, missing file |

The production run used a real Uvicorn process with `RECALLTRACE_ENV=production`
and a temporary database. JSON logs showed `event=security_rejection` for the
`426` and `401` cases and `event=request` with `principal=shared` for the
authorized cases.

**Not verified:** the Docker image was not built because the Docker daemon was
not running on the development machine, and the Caddyfile/systemd unit were not
executed on a Linux host. `docker compose config` only checks the compose file.
A `container` CI job builds the image, proves the unconfigured image fails
preflight, and repeats the `426`/`401`/`200` checks against the container. The
image and the Caddy/systemd examples should not be described as executed until
that job and a real Linux run pass.

## Tests added

- `tests/unit/test_preflight.py` (12): environment parsing, production errors,
  fail-closed startup, fully configured pass, missing/empty scenario directory,
  malformed key configuration, plaintext-key warning without secret leakage,
  unrestricted/invalid proxy lists, summary, build info.
- `tests/unit/test_backup.py` (7): manifest digest/integrity/schema, overwrite
  refusal, restore round-trip and safety copy, force requirement, digest
  mismatch, corrupt file, missing file.
- `tests/unit/test_json_logging.py` (3): structured merge, plain wrap, opt-in
  idempotence.
- `tests/api/test_health.py` extended for `/health/live` and `/health/version`.
- `tests/api/test_security_hardening.py` extended with trusted-proxy parsing and
  fail-closed behaviour for a malformed network list.

## Honest limits

- No identity provider, MFA, session revocation, or per-tenant isolation.
- No encryption at rest; SQLite, the audit JSONL, and the rate-limit DB are
  plaintext on the volume.
- The SQLite limiter is shared per host, not across machines.
- No public-hostname HTTPS deployment or second-machine run was observed.
- No independent security review or penetration test.
- The payload cap is Content-Length based; chunked bodies need the proxy/server
  cap.
- No metrics endpoint and no tamper-evident audit store.

## Assessed effect

- Deployment readiness: **~6.0 → ~7.5** for a single-host synthetic deployment.
- Security controls: **7.5 → ~7.8**. The trusted-proxy restriction and the
  production-mode disable of `/docs`, `/redoc`, and `/openapi.json` close two
  real gaps found while testing, but identity, encryption at rest, tenancy, and
  an independent review are still absent.
- Overall portfolio prototype: **8.8 → 8.9**, with the container build still
  unobserved on this machine.

These are self-assessed estimates, not audited scores.
