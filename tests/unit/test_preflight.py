"""Tests for the deployment preflight and configuration summary."""

import json
from hashlib import sha256
from pathlib import Path
import tempfile

import pytest

from recalltrace.ops.config import (
    DeploymentConfigurationError,
    assert_production_ready,
    build_info,
    deployment_summary,
    environment,
    is_production,
    preflight_report,
    validate_deployment,
)


PRODUCTION = {
    "RECALLTRACE_ENV": "production",
    "RECALLTRACE_API_KEYS": json.dumps({
        f"sha256:{sha256(b'secret').hexdigest()}": {
            "principal": "ops",
            "actions": ["admin"],
        },
    }),
    "RECALLTRACE_REQUIRE_HTTPS": "true",
    "RECALLTRACE_TRUST_PROXY": "true",
    "RECALLTRACE_HSTS_SECONDS": "31536000",
    "RECALLTRACE_ALLOWED_HOSTS": "recalltrace.example.test",
    "RECALLTRACE_RATE_LIMIT": "120",
    "RECALLTRACE_RATE_LIMIT_BACKEND": "sqlite",
    # The test runs as an unprivileged CI user; use a writable path rather than
    # relying on a privileged /var/lib installation.
    "RECALLTRACE_DATABASE_PATH": str(Path(tempfile.gettempdir()) / "recalltrace-preflight.db"),
    "RECALLTRACE_BUILD_SHA": "abc1234",
}


def test_environment_defaults_to_development():
    assert environment({}) == "development"
    assert is_production({}) is False
    assert is_production({"RECALLTRACE_ENV": "PRODUCTION"}) is True


def test_development_is_ready_with_warnings():
    report = preflight_report({})
    assert report["ready"] is True
    assert report["error_count"] == 0
    assert report["warning_count"] > 0


def test_production_without_controls_is_not_ready():
    issues = validate_deployment({"RECALLTRACE_ENV": "production"})
    codes = {issue.code for issue in issues if issue.severity == "error"}
    assert {
        "auth_missing",
        "https_not_required",
        "hsts_disabled",
        "host_allowlist_missing",
        "rate_limit_disabled",
    } <= codes


def test_assert_production_ready_blocks_and_is_skipped_in_development():
    with pytest.raises(DeploymentConfigurationError) as error:
        assert_production_ready({"RECALLTRACE_ENV": "production"})
    assert "auth_missing" in str(error.value)

    # Unknown/development environments do not block startup.
    assert assert_production_ready({}) is None


def test_fully_configured_production_has_no_errors():
    issues = validate_deployment(PRODUCTION)
    assert [issue for issue in issues if issue.severity == "error"] == []
    assert assert_production_ready(PRODUCTION) is None


def test_production_rejects_legacy_direct_admin_writes():
    issues = validate_deployment({**PRODUCTION, "RECALLTRACE_ENABLE_ADMIN_WRITES": "true"})
    errors = {issue.code for issue in issues if issue.severity == "error"}
    assert "legacy_admin_writes_enabled" in errors
    with pytest.raises(DeploymentConfigurationError, match="legacy_admin_writes_enabled"):
        assert_production_ready({**PRODUCTION, "RECALLTRACE_ENABLE_ADMIN_WRITES": "true"})


def test_missing_scenario_directory_fails_production():
    env = {
        **PRODUCTION,
        "RECALLTRACE_SCENARIO_DIRECTORY": "C:/definitely/not/a/scenario/dir",
    }
    issues = validate_deployment(env)
    errors = {issue.code for issue in issues if issue.severity == "error"}
    assert "scenario_directory_missing" in errors


def test_empty_scenario_directory_is_reported(tmp_path):
    env = {
        **PRODUCTION,
        "RECALLTRACE_SCENARIO_DIRECTORY": str(tmp_path),
    }
    issues = validate_deployment(env)
    assert any(issue.code == "scenario_directory_empty" for issue in issues)


def test_malformed_api_keys_fail_preflight():
    env = {**PRODUCTION, "RECALLTRACE_API_KEYS": "{not json"}
    issues = validate_deployment(env)
    errors = {issue.code for issue in issues if issue.severity == "error"}
    assert "invalid_api_key_config" in errors


def test_redis_rate_limit_backend_validates_url_and_is_shared():
    redis = {
        **PRODUCTION,
        "RECALLTRACE_RATE_LIMIT_BACKEND": "redis",
        "RECALLTRACE_REDIS_URL": "rediss://cache.example.test:6379/0",
    }
    issues = validate_deployment(redis)
    assert [issue for issue in issues if issue.severity == "error"] == []
    assert not any(issue.code == "limiter_not_shared" for issue in issues)

    invalid = {**redis, "RECALLTRACE_REDIS_URL": "https://cache.example.test"}
    errors = {issue.code for issue in validate_deployment(invalid) if issue.severity == "error"}
    assert "invalid_redis_url" in errors


def test_unknown_rate_limit_backend_is_rejected():
    issues = validate_deployment({**PRODUCTION, "RECALLTRACE_RATE_LIMIT_BACKEND": "redsi"})
    errors = {issue.code for issue in issues if issue.severity == "error"}
    assert "invalid_rate_limit_backend" in errors


def test_unrestricted_and_invalid_proxy_lists_are_reported():
    unrestricted = validate_deployment({
        **PRODUCTION,
        "RECALLTRACE_TRUST_PROXY": "true",
        "RECALLTRACE_TRUSTED_PROXIES": "",
    })
    assert any(
        issue.code == "proxy_headers_unrestricted" for issue in unrestricted
    )

    invalid = validate_deployment({
        **PRODUCTION,
        "RECALLTRACE_TRUSTED_PROXIES": "not-a-network",
    })
    assert any(
        issue.code == "invalid_trusted_proxies" and issue.severity == "error"
        for issue in invalid
    )


def test_plaintext_keys_are_reported_without_leaking_them():
    env = {
        **PRODUCTION,
        "RECALLTRACE_API_KEYS": json.dumps({
            "super-secret-value": {"principal": "ops", "actions": ["admin"]},
        }),
    }
    issues = validate_deployment(env)
    assert any(issue.code == "plaintext_api_keys" for issue in issues)
    assert "super-secret-value" not in json.dumps([issue.as_dict() for issue in issues])


def test_summary_reports_controls_but_never_secrets():
    summary = deployment_summary(PRODUCTION)
    assert summary["environment"] == "production"
    assert summary["auth_mode"] == "keyed-principals"
    assert summary["hashed_keys"] == 1
    assert summary["principals"] == 1
    assert summary["rate_limit"] == 120
    assert summary["rate_limit_backend"] == "sqlite"
    assert "secret" not in json.dumps(summary)


def test_build_info_is_stable_and_non_secret():
    info = build_info(PRODUCTION)
    assert info["version"] == "0.1.0"
    assert info["build_sha"] == "abc1234"
    assert info["python"]
