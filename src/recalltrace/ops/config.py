"""Environment configuration and a fail-fast production preflight.

RecallTrace runs happily on localhost with no configuration. When
``RECALLTRACE_ENV=production`` is set, :func:`assert_production_ready` refuses
to start unless the deployment has authentication, transport enforcement, and a
request limit. The checks are deliberately conservative and inspect only
environment variables; they do not contact the network or the database.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import os
import platform
from pathlib import Path
from typing import Literal, Mapping
from urllib.parse import urlparse

from recalltrace import __version__
from recalltrace.reliability.security import parse_api_keys, parse_trusted_proxies


PRODUCTION = "production"
DEVELOPMENT = "development"

Severity = Literal["error", "warning"]


@dataclass(frozen=True, slots=True)
class Issue:
    """One preflight finding."""

    severity: Severity
    code: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return asdict(self)


class DeploymentConfigurationError(RuntimeError):
    """Raised when production startup is missing a required control."""

    def __init__(self, issues: list[Issue]) -> None:
        self.issues = issues
        joined = "; ".join(f"{issue.code}: {issue.message}" for issue in issues)
        super().__init__(f"Production configuration is not ready: {joined}")


def _env(environ: Mapping[str, str] | None = None) -> Mapping[str, str]:
    return os.environ if environ is None else environ


def environment(environ: Mapping[str, str] | None = None) -> str:
    return _env(environ).get("RECALLTRACE_ENV", DEVELOPMENT).strip().lower() or DEVELOPMENT


def is_production(environ: Mapping[str, str] | None = None) -> bool:
    return environment(environ) == PRODUCTION


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() == "true"


def _int(value: str | None, default: int = 0) -> int:
    try:
        return int((value or "").strip() or default)
    except ValueError:
        return default


def build_info(environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """Return non-secret build metadata for logs and the version endpoint."""

    source = _env(environ)
    return {
        "service": "recalltrace-api",
        "version": __version__,
        "environment": environment(source),
        "build_sha": source.get("RECALLTRACE_BUILD_SHA", "unknown").strip() or "unknown",
        "build_time": source.get("RECALLTRACE_BUILD_TIME", "unknown").strip() or "unknown",
        "python": platform.python_version(),
        "platform": platform.platform(),
    }


def _auth_mode(environ: Mapping[str, str]) -> str:
    if environ.get("RECALLTRACE_API_KEYS", "").strip():
        return "keyed-principals"
    if environ.get("RECALLTRACE_API_KEY", "").strip():
        return "shared-key"
    return "disabled"


def deployment_summary(environ: Mapping[str, str] | None = None) -> dict[str, object]:
    """Describe the effective deployment controls without leaking secrets."""

    source = _env(environ)
    api_keys = {}
    if source.get("RECALLTRACE_API_KEYS", "").strip():
        try:
            api_keys = parse_api_keys(source.get("RECALLTRACE_API_KEYS", ""))
        except ValueError:
            api_keys = {}
    hashed = sum(1 for key in api_keys if key.startswith("sha256:"))
    return {
        **build_info(source),
        "auth_mode": _auth_mode(source),
        "principals": len(api_keys),
        "hashed_keys": hashed,
        "require_https": _truthy(source.get("RECALLTRACE_REQUIRE_HTTPS")),
        "trust_proxy": _truthy(source.get("RECALLTRACE_TRUST_PROXY")),
        "hsts_seconds": _int(source.get("RECALLTRACE_HSTS_SECONDS")),
        "rate_limit": _int(source.get("RECALLTRACE_RATE_LIMIT")),
        "rate_limit_backend": source.get("RECALLTRACE_RATE_LIMIT_BACKEND", "memory").strip().lower() or "memory",
        "auth_failure_limit": _int(source.get("RECALLTRACE_AUTH_FAILURE_LIMIT"), 10),
        "max_request_bytes": _int(source.get("RECALLTRACE_MAX_REQUEST_BYTES"), 1_000_000),
        "allowed_hosts": source.get("RECALLTRACE_ALLOWED_HOSTS", "").strip(),
        "database_path": source.get("RECALLTRACE_DATABASE_PATH", "data/recalltrace.db"),
        "log_format": source.get("RECALLTRACE_LOG_FORMAT", "plain").strip().lower() or "plain",
    }


def validate_deployment(
    environ: Mapping[str, str] | None = None,
) -> list[Issue]:
    """Return preflight findings.

    Errors block a production start; warnings are surfaced but allowed. Outside
    production the function still reports warnings, which makes it useful as a
    local checklist.
    """

    source = _env(environ)
    production = is_production(source)
    issues: list[Issue] = []

    auth_mode = _auth_mode(source)
    if auth_mode == "disabled":
        issues.append(
            Issue(
                "error" if production else "warning",
                "auth_missing",
                "Set RECALLTRACE_API_KEYS or RECALLTRACE_API_KEY before exposing the API.",
            )
        )

    raw_keys = source.get("RECALLTRACE_API_KEYS", "").strip()
    if raw_keys:
        try:
            parse_api_keys(raw_keys)
        except ValueError as error:
            issues.append(
                Issue(
                    "error",
                    "invalid_api_key_config",
                    f"RECALLTRACE_API_KEYS is malformed: {error}",
                )
            )

    if not _truthy(source.get("RECALLTRACE_REQUIRE_HTTPS")):
        issues.append(
            Issue(
                "error" if production else "warning",
                "https_not_required",
                "Set RECALLTRACE_REQUIRE_HTTPS=true and terminate TLS at a trusted proxy.",
            )
        )

    if _int(source.get("RECALLTRACE_HSTS_SECONDS")) <= 0:
        issues.append(
            Issue(
                "error" if production else "warning",
                "hsts_disabled",
                "Set RECALLTRACE_HSTS_SECONDS to a positive value (for example 31536000).",
            )
        )

    if not source.get("RECALLTRACE_ALLOWED_HOSTS", "").strip():
        issues.append(
            Issue(
                "error" if production else "warning",
                "host_allowlist_missing",
                "Set RECALLTRACE_ALLOWED_HOSTS to the public hostname(s).",
            )
        )

    if _int(source.get("RECALLTRACE_RATE_LIMIT")) <= 0:
        issues.append(
            Issue(
                "error" if production else "warning",
                "rate_limit_disabled",
                "Set RECALLTRACE_RATE_LIMIT to a positive requests-per-minute value.",
            )
        )

    if _truthy(source.get("RECALLTRACE_ENABLE_ADMIN_WRITES")):
        issues.append(
            Issue(
                "error" if production else "warning",
                "legacy_admin_writes_enabled",
                "RECALLTRACE_ENABLE_ADMIN_WRITES exposes direct memory CRUD that "
                "bypasses proposal and regression review. Set it to false and use "
                "/memory-proposals for reviewed writes.",
            )
        )

    backend = source.get("RECALLTRACE_RATE_LIMIT_BACKEND", "memory").strip().lower() or "memory"
    if backend not in {"memory", "sqlite", "redis"}:
        issues.append(
            Issue(
                "error" if production else "warning",
                "invalid_rate_limit_backend",
                "RECALLTRACE_RATE_LIMIT_BACKEND must be memory, sqlite, or redis.",
            )
        )
    elif backend == "memory":
        issues.append(
            Issue(
                "warning",
                "limiter_not_shared",
                "RECALLTRACE_RATE_LIMIT_BACKEND=sqlite shares one window across "
                "worker processes on one host; redis shares it across machines. "
                "The default is per process.",
            )
        )
    elif backend == "redis":
        redis_url = source.get("RECALLTRACE_REDIS_URL", "redis://127.0.0.1:6379/0").strip()
        parsed = urlparse(redis_url)
        if parsed.scheme not in {"redis", "rediss"} or not parsed.hostname:
            issues.append(
                Issue(
                    "error" if production else "warning",
                    "invalid_redis_url",
                    "RECALLTRACE_REDIS_URL must be a redis:// or rediss:// URL with a host.",
                )
            )

    if _truthy(source.get("RECALLTRACE_TRUST_PROXY")) and not _truthy(source.get("RECALLTRACE_REQUIRE_HTTPS")):
        issues.append(
            Issue(
                "warning",
                "proxy_headers_without_https",
                "RECALLTRACE_TRUST_PROXY is on but HTTPS is not required; forwarded "
                "headers are only meaningful behind a trusted proxy.",
            )
        )

    trusted_raw = source.get("RECALLTRACE_TRUSTED_PROXIES", "").strip()
    if _truthy(source.get("RECALLTRACE_TRUST_PROXY")) and not trusted_raw:
        issues.append(
            Issue(
                "warning",
                "proxy_headers_unrestricted",
                "RECALLTRACE_TRUST_PROXY trusts X-Forwarded-* from any caller. Set "
                "RECALLTRACE_TRUSTED_PROXIES to the proxy IPs/CIDRs so a direct "
                "client cannot spoof HTTPS or its rate-limit identity.",
            )
        )
    if trusted_raw:
        try:
            parse_trusted_proxies(trusted_raw)
        except ValueError as error:
            issues.append(
                Issue(
                    "error",
                    "invalid_trusted_proxies",
                    str(error),
                )
            )

    if api_keys_has_plaintext(source):
        issues.append(
            Issue(
                "warning",
                "plaintext_api_keys",
                "RECALLTRACE_API_KEYS contains plaintext secrets. Use sha256:<hex> "
                "entries so the environment file holds only digests.",
            )
        )

    database = source.get("RECALLTRACE_DATABASE_PATH", "").strip()
    if not database:
        issues.append(
            Issue(
                "warning",
                "database_path_default",
                "Set RECALLTRACE_DATABASE_PATH to a private, backed-up volume.",
            )
        )
    else:
        parent = Path(database).expanduser().resolve().parent
        while not parent.exists() and parent != parent.parent:
            parent = parent.parent
        if not os.access(parent, os.W_OK):
            issues.append(
                Issue(
                    "error" if production else "warning",
                    "database_directory_unwritable",
                    f"Database directory is not writable: {parent}",
                )
            )

    scenario_raw = source.get("RECALLTRACE_SCENARIO_DIRECTORY", "").strip()
    if scenario_raw:
        scenario_directory = Path(scenario_raw).expanduser()
    else:
        from recalltrace.scenarios.loader import SCENARIO_DIRECTORY

        scenario_directory = SCENARIO_DIRECTORY
    if not scenario_directory.is_dir():
        issues.append(
            Issue(
                "error" if production else "warning",
                "scenario_directory_missing",
                f"Scenario directory does not exist: {scenario_directory}. Set "
                "RECALLTRACE_SCENARIO_DIRECTORY when running an installed package.",
            )
        )
    elif not any(scenario_directory.glob("*.json")):
        issues.append(
            Issue(
                "error" if production else "warning",
                "scenario_directory_empty",
                f"Scenario directory has no JSON fixtures: {scenario_directory}",
            )
        )

    if not source.get("RECALLTRACE_BUILD_SHA", "").strip():
        issues.append(
            Issue(
                "warning",
                "build_sha_missing",
                "Set RECALLTRACE_BUILD_SHA so logs and /health/version identify the build.",
            )
        )

    return issues


def api_keys_has_plaintext(environ: Mapping[str, str] | None = None) -> bool:
    source = _env(environ)
    raw = source.get("RECALLTRACE_API_KEYS", "").strip()
    if not raw:
        return bool(source.get("RECALLTRACE_API_KEY", "").strip())
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return False
    if not isinstance(data, dict):
        return False
    return any(not str(key).startswith("sha256:") for key in data)


def assert_production_ready(environ: Mapping[str, str] | None = None) -> None:
    """Raise when a production deployment has blocking preflight errors."""

    source = _env(environ)
    if not is_production(source):
        return
    errors = [issue for issue in validate_deployment(source) if issue.severity == "error"]
    if errors:
        raise DeploymentConfigurationError(errors)


def preflight_report(environ: Mapping[str, str] | None = None) -> dict[str, object]:
    """Return a JSON-serializable preflight report for CI and operators."""

    source = _env(environ)
    issues = validate_deployment(source)
    errors = [issue for issue in issues if issue.severity == "error"]
    warnings = [issue for issue in issues if issue.severity == "warning"]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": deployment_summary(source),
        "ready": not errors,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "issues": [issue.as_dict() for issue in issues],
    }


__all__ = [
    "DeploymentConfigurationError",
    "Issue",
    "assert_production_ready",
    "build_info",
    "deployment_summary",
    "environment",
    "is_production",
    "preflight_report",
    "validate_deployment",
]
