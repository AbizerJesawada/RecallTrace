# Security and deployment controls

RecallTrace is a **local, single-workspace research prototype**. The controls
below are a deployment gate, not a certified multi-tenant security product. They
are opt-in so the default localhost workflow is unchanged.

## Threat model

In scope:

- an untrusted caller reaching the HTTP API;
- one key holder trying to read or write another subject's notes;
- a read-only integrator accidentally invoking a write path;
- brute-force guessing of a configured shared key;
- oversized or malformed requests;
- host-header and transport-downgrade mistakes in a reverse-proxy deployment.

Out of scope (not claimed):

- a real identity provider, per-user accounts, or OAuth/OIDC;
- encryption at rest, key management, or secret rotation automation;
- automatic Redis failover or a managed rate-limit service;
- a public internet deployment with real customer data;
- malicious insiders with host access;
- content-level prompt-injection defence beyond treating evidence as data.

## Controls

| Control | Setting | Behaviour |
| --- | --- | --- |
| Shared key | `RECALLTRACE_API_KEY` | One bearer key with full scope. |
| Keyed principals | `RECALLTRACE_API_KEYS` | JSON map of key → principal, subjects, actions. |
| Hashed keys | `RECALLTRACE_API_KEYS` with a `sha256:` key | Store only a digest; callers present the raw secret. |
| Subject scope | `subjects` | Glob allowlist; scoped keys cannot list or touch other subjects. |
| Action scope | `actions` | `read`, `write`, `admin`; admin implies write implies read. |
| Rate limit | `RECALLTRACE_RATE_LIMIT` | Per-client requests per minute. |
| Shared limiter | `RECALLTRACE_RATE_LIMIT_BACKEND=sqlite` | SQLite-backed window shared across processes on one host. |
| Cluster limiter | `RECALLTRACE_RATE_LIMIT_BACKEND=redis` | Optional Redis sorted-set window shared across machines. Requires `recalltrace[redis]` and `RECALLTRACE_REDIS_URL`. |
| Auth throttle | `RECALLTRACE_AUTH_FAILURE_LIMIT` | Failed attempts per minute per client before `429`. |
| Payload cap | `RECALLTRACE_MAX_REQUEST_BYTES` | `413` above the limit (Content-Length based). |
| Transport | `RECALLTRACE_REQUIRE_HTTPS`, `RECALLTRACE_TRUST_PROXY` | Rejects non-HTTPS non-probe requests with `426`. |
| Trusted proxies | `RECALLTRACE_TRUSTED_PROXIES` | Only these IPs/CIDRs may set `X-Forwarded-*`. Empty preserves legacy trust-any behaviour and is reported as a warning. |
| HSTS | `RECALLTRACE_HSTS_SECONDS` | Adds `Strict-Transport-Security` on HTTPS responses. |
| Host allowlist | `RECALLTRACE_ALLOWED_HOSTS` | Rejects unexpected `Host` headers with `400`. |
| Request IDs | always on | Client values are echoed only if they match `[A-Za-z0-9._-]{1,64}`; otherwise a new ID is generated. |
| Hardening headers | always on | `nosniff`, `DENY`, `no-referrer`, `no-store`, CSP, CORP, permissions policy. |
| Fail closed | always on | Malformed key configuration returns `503`, not open access. |

### Example

```powershell
$env:RECALLTRACE_API_KEYS = '{
  "admin-secret": {"principal": "admin", "actions": ["admin"]},
  "reader-secret": {"principal": "reader", "actions": ["read"],
                    "subjects": ["ORDER-*"]},
  "sha256:9f2c...64-hex...": {"principal": "ci", "actions": ["read"]}
}'
$env:RECALLTRACE_RATE_LIMIT = "120"
$env:RECALLTRACE_RATE_LIMIT_BACKEND = "sqlite"
$env:RECALLTRACE_RATE_LIMIT_DB = "data/rate-limit.db"
# For a multi-machine deployment instead:
# $env:RECALLTRACE_RATE_LIMIT_BACKEND = "redis"
# $env:RECALLTRACE_REDIS_URL = "rediss://cache.example.test:6379/0"
# $env:RECALLTRACE_REDIS_PREFIX = "recalltrace:rate:"
$env:RECALLTRACE_AUTH_FAILURE_LIMIT = "10"
$env:RECALLTRACE_MAX_REQUEST_BYTES = "1000000"
$env:RECALLTRACE_REQUIRE_HTTPS = "true"
$env:RECALLTRACE_TRUST_PROXY = "true"
$env:RECALLTRACE_TRUSTED_PROXIES = "172.16.0.0/12"
$env:RECALLTRACE_HSTS_SECONDS = "31536000"
$env:RECALLTRACE_ALLOWED_HOSTS = "recalltrace.example.test"
```

When action scopes are configured, direct legacy CRUD and proposal
approve/reject/rollback require `admin`; proposal creation and working-memory
mutations require `write`; retrieval, dependency analysis, and advisory reads
require `read`. Keys without `actions` keep full scope for backward
compatibility.

## Direct admin writes

`RECALLTRACE_ENABLE_ADMIN_WRITES=false` disables `POST/PUT/DELETE /memories`,
the legacy CRUD path that bypasses proposal review and saved regression guards.
Production defaults this switch to **false** when it is unset, and the preflight
reports `legacy_admin_writes_enabled` as an error if it is explicitly enabled.
Local development keeps the historical permissive default unless the operator
sets it to `false`. Prefer `/memory-proposals` for every active-memory change.

Proposal and regression documents can span several subjects. All
`/memory-proposals` and `/regression-tests` routes therefore require an
**unscoped workspace principal**; even subject-scoped admin keys are denied.
Regression capture, retirement, and reconfirmation additionally require `admin`;
listing and revision-history detail require `read`; proposal preview requires
`write`. Lifecycle writes use explicit revision/key CAS, and reconfirmation also
checks the digest of the reviewed current memory snapshots. The server records
the authenticated principal separately from the self-declared reviewer. Bounded-agent runs carrying `proposal_cases`
require the same unscoped access; subject-scoped retrieve/answer-only runs remain
available. This conservative boundary avoids exposing
historical cross-subject evidence through frozen snapshots or automatic replays.
See the [regression workflow](regression-tests.md).

## Fail-closed startup preflight

Set `RECALLTRACE_ENV=production` to turn the deployment checklist into a startup
gate. The API raises `DeploymentConfigurationError` before serving traffic when
authentication, HTTPS enforcement, HSTS, a host allowlist, or a request limit is
missing. Run the same check without starting the server:

```powershell
recalltrace-preflight --json
```

Warnings cover a per-process limiter, plaintext key material, the default
database path, and a missing build SHA. `--strict` promotes warnings to a
non-zero exit for CI. See the [deployment runbook](deployment.md) for the full
procedure, backup/restore commands, and the container and systemd examples.

## Deployment checklist

1. Put a TLS-terminating reverse proxy (Caddy, nginx, or a cloud load balancer)
   in front of the API. Do not expose Uvicorn directly.
2. Set `RECALLTRACE_REQUIRE_HTTPS=true`, `RECALLTRACE_TRUST_PROXY=true`, and a
   non-zero `RECALLTRACE_HSTS_SECONDS`. Set
   `RECALLTRACE_TRUSTED_PROXIES` to the proxy's IPs/CIDRs so a direct client
   cannot spoof `X-Forwarded-*`.
3. Set `RECALLTRACE_ALLOWED_HOSTS` to the public hostname.
4. Use per-principal keys with the narrowest `subjects` and `actions` that work.
5. Enable a request limit. Use `RECALLTRACE_RATE_LIMIT_BACKEND=sqlite` for
   multiple workers on one host. For multiple machines, install
   `recalltrace[redis]` and set `RECALLTRACE_RATE_LIMIT_BACKEND=redis` plus
   `RECALLTRACE_REDIS_URL`. The Redis limiter uses server time and a sorted-set
   sliding window, so clients do not need synchronized clocks.
6. Keep the SQLite database and rate-limit file on a private volume, and restrict
   filesystem permissions to the service account.
7. Run as a non-root user and keep the service on a private network.
8. Take and test backups; forgetting is reversible but not a backup strategy.

Sample Caddy stanza:

```caddyfile
recalltrace.example.test {
    reverse_proxy 127.0.0.1:8000
    header {
        Strict-Transport-Security "max-age=31536000; includeSubDomains"
    }
}
```

## Residual risks (disclosed, not hidden)

- **No identity provider.** Keys are bearer secrets; hashed configuration avoids
  storing plaintext, but there is still no session, MFA, or revocation API.
- **Coarse authorization.** Subject scope is a glob on the subject string, and
  roles are three all-or-nothing actions.
- **Forwarded-header trust is configuration.** When `RECALLTRACE_TRUST_PROXY=true`
  and `RECALLTRACE_TRUSTED_PROXIES` is empty, any caller can set
  `X-Forwarded-Proto` or `X-Forwarded-For`. Keep the proxy list set and the API
  bound to a private/loopback interface. The shipped Docker and systemd commands
  pass `--no-proxy-headers` so Uvicorn cannot rewrite the scheme before this
  check runs.
- **Content-Length only.** A chunked request without `Content-Length` is not
  counted by the application layer; the reverse proxy or ASGI server must cap
  body size.
- **Rate-limit scope depends on the backend.** The default is per process;
  SQLite shares one host; Redis is optional and requires an available external
  Redis service. A Redis outage or misconfiguration is not retried silently, so
  monitor the limiter dependency. Unknown backend names fail startup/preflight.
- **No encryption at rest.** SQLite files and audit logs are plaintext on disk.
- **Append-only retention.** Memory versions, proposal snapshots, audit rows, and
  regression revisions intentionally retain historical content. There is no
  purge/erasure endpoint; deletion is a tombstone and backups keep prior copies.
  A real deployment handling personal data needs an external retention and
  key-management policy before use.
- **No persistent security audit.** Security events are structured log lines;
  they are not tamper-evident and depend on log collection.
- **Live model output is untrusted.** Model answers and proposed writes are
  not authorization; approval remains a human/admin action.

## Tests

- `tests/api/test_security.py` — headers, request IDs, shared key, rate limit.
- `tests/api/test_security_scoping.py` — subject isolation for list/read/
  retrieve/create.
- `tests/api/test_security_hardening.py` — action scopes, payload cap, HTTPS,
  HSTS, host allowlist, request-ID sanitization, auth throttling, hashed keys,
  and fail-closed configuration.
- `tests/unit/test_sqlite_rate_limiter.py` — shared window, key separation,
  persistence across instances.
- `tests/unit/test_redis_rate_limiter.py` — shared Redis window, key separation,
  reset, backend selection, and unknown-backend rejection.
