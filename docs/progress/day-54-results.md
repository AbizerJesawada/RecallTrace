# Day 54 — Security hardening

This addresses the weakest assessed dimension (security/production). The goal is
not to claim production certification; it is to close concrete, testable gaps
while disclosing what remains.

## Changes

1. **Action-scoped principals.** `RECALLTRACE_API_KEYS` entries may now include
   `actions: ["read", "write", "admin"]`. `admin` implies `write` implies `read`.
   Omitting `actions` preserves full backward-compatible scope.
   - direct legacy CRUD (`POST/PUT/DELETE /memories`) → `admin`;
   - proposal approve/reject/rollback → `admin`;
   - proposal creation and working-memory mutations → `write`;
   - retrieval, dependency analysis, and advisory reads → `read`.
2. **Shared SQLite rate limiter.** `RECALLTRACE_RATE_LIMIT_BACKEND=sqlite` and
   `RECALLTRACE_RATE_LIMIT_DB` provide a sliding window shared by multiple
   processes on one host (`BEGIN IMMEDIATE` serializes writers). The default
   in-process limiter is unchanged.
3. **Auth-failure throttling.** `RECALLTRACE_AUTH_FAILURE_LIMIT` (default 10/min)
   returns `429` with `Retry-After` after repeated bad keys.
4. **Transport and edge controls.** Optional `RECALLTRACE_REQUIRE_HTTPS` (`426`),
   HSTS on HTTPS responses, `RECALLTRACE_ALLOWED_HOSTS` (`400`), and
   `RECALLTRACE_MAX_REQUEST_BYTES` (`413`).
5. **Request-ID hygiene.** Caller IDs are echoed only when they match
   `[A-Za-z0-9._-]{1,64}`; otherwise a fresh ID is generated.
6. **Headers and logging.** Added CSP, CORP, and cross-domain-policy headers;
   security rejections are structured `recalltrace.security` log events.
7. **Hashed key configuration.** A `RECALLTRACE_API_KEYS` map key prefixed
   `sha256:` is a digest. Callers present the raw secret; the server hashes and
   constant-time compares, so the configuration need not hold plaintext keys.

## Tests added

- `tests/api/test_security_hardening.py` (13 tests): read-only denial, writer
  still needing admin for direct CRUD, admin success, agent write denial,
  oversized payload, HTTPS/proxy, HSTS, host allowlist, request-ID
  sanitization, auth throttling, fail-closed action config.
- `tests/unit/test_sqlite_rate_limiter.py` (3 tests): shared window, key
  separation/reset, persistence across instances.

Full suite: **417 passed**.

## Honest limits

- No identity provider, MFA, session revocation, or user accounts. Keys are
  bearer secrets in configuration.
- Authorization is coarse: a subject glob plus three all-or-nothing actions.
- The payload cap is Content-Length based; a chunked body without the header
  must be capped by the reverse proxy or ASGI server.
- The SQLite limiter is per-host, not cross-machine.
- No encryption at rest; SQLite and logs are plaintext on disk.
- No tamper-evident security audit; events are log lines.
- No observed HTTPS deployment or second-machine run.

## Configuration reference

See [security.md](../security.md) for the full table, a sample configuration,
a Caddy stanza, and the deployment checklist.
