"""Optional deployment controls: principals, scopes, limits, transport, hardening.

RecallTrace is a local, single-workspace prototype. These controls are a
deployment gate, **not** a full multi-tenant identity system. They are opt-in so
the default localhost workflow and the test suite are unchanged.

* ``RECALLTRACE_API_KEYS`` -- JSON object mapping a key to a principal::

      {"alice-key": {"principal": "alice", "subjects": ["ORDER-*"],
                     "actions": ["read"]},
       "sha256:<64 hex chars>": {"principal": "ops", "actions": ["admin"]}}

  * ``subjects``: optional glob allowlist. A scoped principal can only read or
    write notes whose subject matches, and cannot list the whole store.
  * ``actions``: optional ``read`` / ``write`` / ``admin`` scopes. ``admin``
    implies ``write`` implies ``read``. Omitting ``actions`` grants all scopes
    for backward compatibility.
  * A map key prefixed ``sha256:`` is a digest. Callers present the raw secret;
    the server hashes it and compares, so the configuration does not contain the
    plaintext key.
* ``RECALLTRACE_API_KEY`` -- a single shared key with full scope, used when
  ``RECALLTRACE_API_KEYS`` is not set.
* ``RECALLTRACE_RATE_LIMIT`` -- requests per minute per client; ``0`` disables.
* ``RECALLTRACE_RATE_LIMIT_BACKEND`` -- ``memory`` (default, per process),
  ``sqlite`` (shared across processes on one host), or ``redis`` (shared across
  machines).
* ``RECALLTRACE_RATE_LIMIT_DB`` -- SQLite path for the shared limiter.
* ``RECALLTRACE_REDIS_URL`` -- Redis URL for the cluster-wide limiter.
* ``RECALLTRACE_REDIS_PREFIX`` -- key prefix for the Redis limiter.
* ``RECALLTRACE_AUTH_FAILURE_LIMIT`` -- failed auth attempts per minute per
  client before returning ``429``; ``0`` disables (default ``10``).
* ``RECALLTRACE_MAX_REQUEST_BYTES`` -- reject larger bodies with ``413``;
  ``0`` disables (default ``1000000``).
* ``RECALLTRACE_REQUIRE_HTTPS`` -- when true, non-HTTPS non-probe requests are
  rejected with ``426``. ``RECALLTRACE_TRUST_PROXY`` must be true to honor
  ``X-Forwarded-Proto`` from a reverse proxy.
* ``RECALLTRACE_TRUSTED_PROXIES`` -- comma-separated IPs/CIDRs allowed to set
  ``X-Forwarded-*`` when ``RECALLTRACE_TRUST_PROXY=true``. Empty keeps the
  legacy behaviour of trusting any caller; set it in production so a direct
  client cannot spoof HTTPS or its rate-limit identity.
* ``RECALLTRACE_HSTS_SECONDS`` -- emit ``Strict-Transport-Security`` on HTTPS
  responses with this max-age; ``0`` disables.
* ``RECALLTRACE_ALLOWED_HOSTS`` -- comma-separated host allowlist; empty allows
  any. Supports ``*`` globs.

Keys are compared in constant time. Subject scoping is coarse (glob on the
subject string) and does **not** replace HTTPS, per-request identity, or a real
identity provider. The SQLite limiter is shared across processes on one host.
The optional Redis limiter coordinates across machines.
"""

from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatchcase
from hashlib import sha256
import hmac
from ipaddress import ip_address, ip_network
import json
import os
from pathlib import Path
import re
import sqlite3
import string
import threading
from collections import defaultdict, deque
from time import monotonic
from uuid import uuid4

from fastapi import HTTPException, Request

PROBE_PATHS = frozenset(
    {
        "/health",
        "/health/live",
        "/health/version",
        "/health/ready",
        "/docs",
        "/openapi.json",
        "/redoc",
    }
)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cross-Origin-Resource-Policy": "same-origin",
    "X-Permitted-Cross-Domain-Policies": "none",
}

VALID_ACTIONS = frozenset({"read", "write", "admin"})

_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


@dataclass(frozen=True, slots=True)
class Principal:
    name: str
    # None means full scope; otherwise the subject must match one pattern.
    subjects: tuple[str, ...] | None = None
    # None means every action; otherwise only the listed (expanded) actions.
    actions: frozenset[str] | None = None

    @property
    def scoped(self) -> bool:
        return self.subjects is not None

    @property
    def restricted(self) -> bool:
        return self.actions is not None

    def can(self, action: str) -> bool:
        return self.actions is None or action in self.actions


ANONYMOUS = Principal("anonymous", None, None)
READ_ONLY = Principal("read-only", None, frozenset({"read"}))


def configured_api_key() -> str:
    return os.getenv("RECALLTRACE_API_KEY", "").strip()


def _expand_actions(values: list[str]) -> frozenset[str]:
    actions = set(values)
    if "admin" in actions:
        actions |= {"read", "write"}
    if "write" in actions:
        actions.add("read")
    return frozenset(actions)


def parse_api_keys(raw: str) -> dict[str, Principal]:
    """Parse a raw ``RECALLTRACE_API_KEYS`` JSON object."""

    raw = raw.strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ValueError("RECALLTRACE_API_KEYS must be valid JSON") from error
    if not isinstance(data, dict) or not data:
        raise ValueError("RECALLTRACE_API_KEYS must be a non-empty object")
    keys: dict[str, Principal] = {}
    for index, (key, value) in enumerate(data.items()):
        if not key:
            raise ValueError("API keys cannot be empty")
        if key.startswith("sha256:"):
            digest = key[len("sha256:") :].lower()
            if len(digest) != 64 or any(char not in string.hexdigits for char in digest):
                raise ValueError("sha256 key entries need 64 hex characters")
        if not isinstance(value, dict):
            raise ValueError("Each API key entry must be an object")
        subjects = value.get("subjects")
        if subjects is not None:
            if (
                not isinstance(subjects, list)
                or not subjects
                or not all(isinstance(item, str) and item.strip() for item in subjects)
            ):
                raise ValueError("subjects must be a non-empty list of patterns")
            subjects = tuple(item.strip() for item in subjects)
        actions = value.get("actions")
        if actions is not None:
            if (
                not isinstance(actions, list)
                or not actions
                or not all(isinstance(item, str) and item in VALID_ACTIONS for item in actions)
            ):
                raise ValueError("actions must be a non-empty list of read/write/admin")
            actions = _expand_actions(actions)
        keys[key] = Principal(str(value.get("principal") or f"key-{index}"), subjects, actions)
    return keys


def configured_api_keys() -> dict[str, Principal]:
    """Parse ``RECALLTRACE_API_KEYS``; raise ``ValueError`` when malformed."""

    return parse_api_keys(os.getenv("RECALLTRACE_API_KEYS", ""))


def is_probe_path(path: str) -> bool:
    return path in PROBE_PATHS


def _presented_key(request: Request) -> str:
    authorization = request.headers.get("authorization", "")
    if authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return request.headers.get("x-api-key", "").strip()


def authenticate(request: Request) -> Principal | None:
    """Return the request principal, or None when authentication fails.

    Raises ``ValueError`` when ``RECALLTRACE_API_KEYS`` is malformed, so the
    caller can fail closed with a configuration error instead of silently
    disabling authentication.
    """

    keys = configured_api_keys()
    if keys:
        presented = _presented_key(request)
        if not presented:
            return None
        presented_digest = sha256(presented.encode("utf-8")).hexdigest()
        match: Principal | None = None
        # Iterate every key so a wrong key does not short-circuit on position.
        for candidate, principal in keys.items():
            if candidate.startswith("sha256:"):
                if hmac.compare_digest(presented_digest, candidate[len("sha256:") :].lower()):
                    match = principal
            elif hmac.compare_digest(presented, candidate):
                match = principal
        return match
    expected = configured_api_key()
    if not expected:
        return ANONYMOUS
    presented = _presented_key(request)
    if presented and hmac.compare_digest(presented, expected):
        return Principal("shared", None, None)
    return None


def authorized(request: Request) -> bool:
    """Backward-compatible boolean check used by older callers."""

    return authenticate(request) is not None


def subject_allowed(principal: Principal | None, subject: str | None) -> bool:
    if principal is None or principal.subjects is None:
        return True
    if subject is None:
        return False
    return any(fnmatchcase(subject, pattern) for pattern in principal.subjects)


def require_subject_access(request: Request, subject: str | None) -> None:
    """FastAPI dependency: reject a scoped key outside its subject allowlist."""

    principal = getattr(request.state, "principal", None)
    if not subject_allowed(principal, subject):
        raise HTTPException(403, "API key is not scoped to this subject.")


def require_action(request: Request, action: str) -> None:
    """Reject a principal that lacks ``action`` (read/write/admin)."""

    principal = getattr(request.state, "principal", None)
    if principal is None:
        raise HTTPException(401, "A valid API key is required.")
    if not principal.can(action):
        raise HTTPException(403, f"API key lacks the '{action}' permission.")


def require_review_workspace(request: Request) -> None:
    """Frozen review documents can span subjects; scoped keys must fail closed."""

    require_action(request, "read")
    principal = request.state.principal
    if principal.scoped:
        raise HTTPException(403, "Review documents require an unscoped workspace key.")


def client_key(request: Request) -> str:
    if forwarded_headers_trusted(request):
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",", 1)[0].strip() or "unknown"
    return request.client.host if request.client else "unknown"


def parse_trusted_proxies(raw: str) -> tuple:
    """Parse a comma-separated IP/CIDR list into network objects."""

    raw = raw.strip()
    if not raw:
        return ()
    networks = []
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        try:
            networks.append(ip_network(item, strict=False))
        except ValueError as error:
            raise ValueError(f"Invalid RECALLTRACE_TRUSTED_PROXIES entry: {item}") from error
    return tuple(networks)


def configured_trusted_proxies() -> tuple:
    """Parse ``RECALLTRACE_TRUSTED_PROXIES`` into network objects."""

    return parse_trusted_proxies(os.getenv("RECALLTRACE_TRUSTED_PROXIES", ""))


def proxy_is_trusted(host: str | None) -> bool:
    """Whether forwarded headers from ``host`` may be believed.

    With no configured networks this preserves the previous behaviour of
    trusting any caller. A malformed network list fails closed (untrusted).
    """

    if os.getenv("RECALLTRACE_TRUST_PROXY", "").lower() != "true":
        return False
    try:
        networks = configured_trusted_proxies()
    except ValueError:
        return False
    if not networks:
        return True
    if not host:
        return False
    try:
        address = ip_address(host)
    except ValueError:
        return False
    return any(address in network for network in networks)


def forwarded_headers_trusted(request: Request) -> bool:
    return proxy_is_trusted(request.client.host if request.client else None)


class RateLimiter:
    """A small in-process sliding-window limiter.

    This bounds a single process only. Use ``SqliteRateLimiter`` when several
    workers on one host must share a limit; neither is a cluster-wide limiter.
    """

    def __init__(self) -> None:
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window_seconds: float = 60.0) -> tuple[bool, int]:
        now = monotonic()
        with self._lock:
            events = self._events[key]
            while events and now - events[0] >= window_seconds:
                events.popleft()
            if len(events) >= limit:
                retry_after = max(1, int(window_seconds - (now - events[0])))
                return False, retry_after
            events.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


class SqliteRateLimiter:
    """A shared sliding-window limiter backed by a small SQLite file.

    ``BEGIN IMMEDIATE`` serializes competing processes on the same host, so the
    limit holds across workers. It does not coordinate across machines.
    """

    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        parent = Path(self.path).parent
        if parent and not parent.exists():
            parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS rate_limit_events (key TEXT NOT NULL, at REAL NOT NULL)")
            connection.execute("CREATE INDEX IF NOT EXISTS ix_rate_limit_key_at ON rate_limit_events (key, at)")

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=5.0, isolation_level=None)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA busy_timeout=5000")
        return connection

    def allow(self, key: str, limit: int, window_seconds: float = 60.0) -> tuple[bool, int]:
        now = monotonic()
        cutoff = now - window_seconds
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("DELETE FROM rate_limit_events WHERE at < ?", (cutoff,))
            row = connection.execute(
                "SELECT COUNT(*), MIN(at) FROM rate_limit_events WHERE key = ?",
                (key,),
            ).fetchone()
            count = int(row[0] or 0)
            oldest = row[1]
            if count >= limit:
                retry_after = max(1, int(window_seconds - (now - oldest))) if oldest else 1
                connection.execute("COMMIT")
                return False, retry_after
            connection.execute("INSERT INTO rate_limit_events (key, at) VALUES (?, ?)", (key, now))
            connection.execute("COMMIT")
            return True, 0
        except Exception:
            try:
                connection.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise
        finally:
            connection.close()

    def reset(self) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM rate_limit_events")


_REDIS_ALLOW_SCRIPT = """
local key = KEYS[1]
local limit = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local member = ARGV[3]
local t = redis.call('TIME')
local now = tonumber(t[1]) + tonumber(t[2]) / 1000000
local cutoff = now - window
redis.call('ZREMRANGEBYSCORE', key, '-inf', cutoff)
local count = redis.call('ZCARD', key)
if count >= limit then
  local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
  local retry = 1
  if oldest[2] then
    retry = math.max(1, math.ceil((tonumber(oldest[2]) + window) - now))
  end
  redis.call('PEXPIRE', key, math.ceil(window * 1000))
  return {0, retry}
end
redis.call('ZADD', key, now, member)
redis.call('PEXPIRE', key, math.ceil(window * 1000))
return {1, 0}
"""


class RedisRateLimiter:
    """A cluster-wide sliding-window limiter backed by Redis.

    Redis server time is used for the window so clients on different machines do
    not need synchronized clocks. Redis is optional; install ``recalltrace[redis]``
    and set ``RECALLTRACE_RATE_LIMIT_BACKEND=redis``.
    """

    def __init__(
        self,
        url: str,
        *,
        prefix: str = "recalltrace:rate:",
        client=None,
    ) -> None:
        if client is None:
            try:
                import redis
            except ImportError as error:  # pragma: no cover - dependency-specific
                raise RuntimeError(
                    "Redis rate limiting requires the optional redis package: pip install 'recalltrace[redis]'."
                ) from error
            client = redis.Redis.from_url(
                url,
                decode_responses=True,
                socket_connect_timeout=2.0,
                socket_timeout=2.0,
            )
        self._client = client
        self._prefix = prefix
        self._script = client.register_script(_REDIS_ALLOW_SCRIPT)

    def allow(self, key: str, limit: int, window_seconds: float = 60.0) -> tuple[bool, int]:
        allowed, retry_after = self._script(
            keys=[self._prefix + key],
            args=[limit, window_seconds, uuid4().hex],
        )
        return bool(int(allowed)), int(retry_after)

    def reset(self) -> None:
        batch: list[str] = []
        for key in self._client.scan_iter(match=self._prefix + "*"):
            batch.append(key)
            if len(batch) >= 100:
                self._client.delete(*batch)
                batch.clear()
        if batch:
            self._client.delete(*batch)


_PROCESS_LIMITER = RateLimiter()
_AUTH_FAILURE_LIMITER = RateLimiter()
_SHARED_LIMITERS: dict[str, SqliteRateLimiter] = {}
_REDIS_LIMITERS: dict[tuple[str, str], RedisRateLimiter] = {}
_SHARED_LOCK = threading.Lock()


def active_rate_limiter() -> RateLimiter | SqliteRateLimiter | RedisRateLimiter:
    backend = os.getenv("RECALLTRACE_RATE_LIMIT_BACKEND", "memory").strip().lower()
    if backend == "memory":
        return _PROCESS_LIMITER
    if backend == "sqlite":
        path = os.getenv("RECALLTRACE_RATE_LIMIT_DB", "data/rate-limit.db").strip()
        with _SHARED_LOCK:
            sqlite_limiter = _SHARED_LIMITERS.get(path)
            if sqlite_limiter is None:
                sqlite_limiter = SqliteRateLimiter(path)
                _SHARED_LIMITERS[path] = sqlite_limiter
            return sqlite_limiter
    if backend == "redis":
        url = os.getenv("RECALLTRACE_REDIS_URL", "redis://127.0.0.1:6379/0").strip()
        prefix = os.getenv("RECALLTRACE_REDIS_PREFIX", "recalltrace:rate:").strip() or "recalltrace:rate:"
        with _SHARED_LOCK:
            redis_limiter = _REDIS_LIMITERS.get((url, prefix))
            if redis_limiter is None:
                redis_limiter = RedisRateLimiter(url, prefix=prefix)
                _REDIS_LIMITERS[(url, prefix)] = redis_limiter
            return redis_limiter
    raise ValueError(f"Unsupported RECALLTRACE_RATE_LIMIT_BACKEND: {backend!r}")


def auth_failure_limiter() -> RateLimiter:
    return _AUTH_FAILURE_LIMITER


def configured_rate_limit() -> int:
    try:
        return max(0, int(os.getenv("RECALLTRACE_RATE_LIMIT", "0") or 0))
    except ValueError:
        return 0


def configured_auth_failure_limit() -> int:
    try:
        return max(0, int(os.getenv("RECALLTRACE_AUTH_FAILURE_LIMIT", "10") or 0))
    except ValueError:
        return 10


def configured_max_request_bytes() -> int:
    try:
        return max(0, int(os.getenv("RECALLTRACE_MAX_REQUEST_BYTES", "1000000") or 0))
    except ValueError:
        return 1_000_000


def require_https() -> bool:
    return os.getenv("RECALLTRACE_REQUIRE_HTTPS", "").lower() == "true"


def is_https(request: Request) -> bool:
    if request.url.scheme == "https":
        return True
    if forwarded_headers_trusted(request):
        forwarded = request.headers.get("x-forwarded-proto", "")
        return forwarded.split(",", 1)[0].strip().lower() == "https"
    return False


def configured_hsts_seconds() -> int:
    try:
        return max(0, int(os.getenv("RECALLTRACE_HSTS_SECONDS", "0") or 0))
    except ValueError:
        return 0


def allowed_hosts() -> tuple[str, ...] | None:
    raw = os.getenv("RECALLTRACE_ALLOWED_HOSTS", "").strip()
    if not raw:
        return None
    return tuple(item.strip().lower() for item in raw.split(",") if item.strip())


def host_allowed(request: Request) -> bool:
    patterns = allowed_hosts()
    if patterns is None:
        return True
    host = request.headers.get("host", "")
    if host.startswith("["):
        host = host.split("]", 1)[0] + "]"
    elif ":" in host:
        host = host.rsplit(":", 1)[0]
    host = host.lower()
    return any(fnmatchcase(host, pattern) for pattern in patterns)


def sanitized_request_id(request: Request) -> str:
    candidate = request.headers.get("x-request-id", "").strip()
    if _REQUEST_ID.fullmatch(candidate):
        return candidate
    from uuid import uuid4

    return uuid4().hex


def content_length(request: Request) -> int:
    raw = request.headers.get("content-length", "").strip()
    if not raw:
        return 0
    try:
        return max(0, int(raw))
    except ValueError:
        return 0
