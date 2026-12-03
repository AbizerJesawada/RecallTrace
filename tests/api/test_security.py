"""Tests for the opt-in deployment controls."""

import pytest
from fastapi.testclient import TestClient

from recalltrace.main import app, rate_limiter
from recalltrace.reliability.security import auth_failure_limiter


@pytest.fixture
def client():
    rate_limiter.reset()
    auth_failure_limiter().reset()
    with TestClient(app) as test_client:
        yield test_client
    rate_limiter.reset()
    auth_failure_limiter().reset()


def test_security_headers_and_generated_request_id(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Request-ID"]


def test_caller_request_id_is_echoed(client):
    response = client.get("/health", headers={"X-Request-ID": "trace-123"})
    assert response.headers["X-Request-ID"] == "trace-123"


def test_api_key_is_required_only_when_configured(client, monkeypatch):
    monkeypatch.setenv("RECALLTRACE_API_KEY", "local-secret")
    assert client.get("/scenarios").status_code == 401
    assert client.get("/scenarios", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.get(
        "/scenarios", headers={"Authorization": "Bearer local-secret"}
    ).status_code == 200
    assert client.get("/scenarios", headers={"X-API-Key": "local-secret"}).status_code == 200


def test_probe_routes_stay_open_when_a_key_is_configured(client, monkeypatch):
    monkeypatch.setenv("RECALLTRACE_API_KEY", "local-secret")
    assert client.get("/health").status_code == 200


def test_rate_limit_returns_429_with_retry_after(client, monkeypatch):
    monkeypatch.delenv("RECALLTRACE_API_KEY", raising=False)
    monkeypatch.setenv("RECALLTRACE_RATE_LIMIT", "2")
    assert client.get("/scenarios").status_code == 200
    assert client.get("/scenarios").status_code == 200
    blocked = client.get("/scenarios")
    assert blocked.status_code == 429
    assert blocked.headers["Retry-After"].isdigit()
    assert "request_id" in blocked.json()


def test_rate_limit_is_disabled_by_default(client, monkeypatch):
    monkeypatch.delenv("RECALLTRACE_API_KEY", raising=False)
    monkeypatch.delenv("RECALLTRACE_RATE_LIMIT", raising=False)
    for _ in range(5):
        assert client.get("/scenarios").status_code == 200
