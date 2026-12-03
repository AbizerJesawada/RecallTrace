"""Tests for action scopes, transport, payload, host, and auth hardening."""

from collections.abc import Generator
from hashlib import sha256
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from recalltrace.database import Base, get_database_session
from recalltrace.main import app, rate_limiter
from recalltrace.reliability.security import auth_failure_limiter, proxy_is_trusted

KEYS = {
    "admin-key": {"principal": "admin", "actions": ["admin"]},
    "writer-key": {"principal": "writer", "actions": ["write"]},
    "reader-key": {"principal": "reader", "actions": ["read"]},
}


def reset_limiters() -> None:
    rate_limiter.reset()
    auth_failure_limiter().reset()


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    reset_limiters()
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override_database_session() -> Generator[Session, None, None]:
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_database_session] = override_database_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    reset_limiters()
    engine.dispose()


@pytest.fixture
def keys(monkeypatch):
    monkeypatch.setenv("RECALLTRACE_API_KEYS", json.dumps(KEYS))
    monkeypatch.delenv("RECALLTRACE_API_KEY", raising=False)
    monkeypatch.delenv("RECALLTRACE_RATE_LIMIT", raising=False)
    monkeypatch.delenv("RECALLTRACE_AUTH_FAILURE_LIMIT", raising=False)
    return KEYS


def auth(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


def memory_payload(memory_id: str = "note") -> dict:
    return {
        "memory_id": memory_id,
        "content": "ORDER-003 fact.",
        "memory_type": "fact",
        "source": "fixture",
        "metadata": {"subject": "ORDER-003"},
    }


def test_read_only_key_cannot_write(client: TestClient, keys):
    response = client.post("/memories", headers=auth("reader-key"), json=memory_payload())
    assert response.status_code == 403
    assert "admin" in response.json()["detail"]


def test_writer_key_still_needs_admin_for_direct_crud(client: TestClient, keys):
    response = client.post("/memories", headers=auth("writer-key"), json=memory_payload())
    assert response.status_code == 403


def test_admin_key_can_write_and_reader_can_read(client: TestClient, keys):
    created = client.post("/memories", headers=auth("admin-key"), json=memory_payload())
    assert created.status_code == 201, created.text
    listed = client.get("/memories", headers=auth("reader-key"))
    assert listed.status_code == 200
    assert [item["memory_id"] for item in listed.json()] == ["note"]


def test_read_only_key_cannot_run_the_agent(client: TestClient, keys):
    response = client.post("/agent/run", headers=auth("reader-key"), json={
        "question": "Is anything missing?",
        "subject": "ORDER-003",
        "session_id": "s",
        "as_of": "2026-09-25",
    })
    assert response.status_code == 403
    assert "write" in response.json()["detail"]


def test_oversized_payload_is_rejected(client: TestClient, monkeypatch):
    monkeypatch.delenv("RECALLTRACE_API_KEY", raising=False)
    monkeypatch.setenv("RECALLTRACE_MAX_REQUEST_BYTES", "100")
    response = client.post("/memories", json={
        **memory_payload(),
        "content": "x" * 500,
    })
    assert response.status_code == 413


def test_https_can_be_required_and_proxy_header_is_honored(client: TestClient, monkeypatch):
    monkeypatch.delenv("RECALLTRACE_API_KEY", raising=False)
    monkeypatch.setenv("RECALLTRACE_REQUIRE_HTTPS", "true")
    monkeypatch.setenv("RECALLTRACE_TRUST_PROXY", "true")
    assert client.get("/scenarios").status_code == 426
    forwarded = client.get("/scenarios", headers={"X-Forwarded-Proto": "https"})
    assert forwarded.status_code == 200


def test_hsts_is_emitted_only_for_https(client: TestClient, monkeypatch):
    monkeypatch.setenv("RECALLTRACE_HSTS_SECONDS", "31536000")
    monkeypatch.setenv("RECALLTRACE_TRUST_PROXY", "true")
    plain = client.get("/health")
    assert "Strict-Transport-Security" not in plain.headers
    secure = client.get("/health", headers={"X-Forwarded-Proto": "https"})
    assert secure.headers["Strict-Transport-Security"].startswith("max-age=31536000")


def test_allowed_hosts_rejects_unknown_hosts(client: TestClient, monkeypatch):
    monkeypatch.delenv("RECALLTRACE_API_KEY", raising=False)
    monkeypatch.setenv("RECALLTRACE_API_KEY", "")
    monkeypatch.setenv("RECALLTRACE_ALLOWED_HOSTS", "example.test")
    assert client.get("/scenarios").status_code == 400
    monkeypatch.setenv("RECALLTRACE_ALLOWED_HOSTS", "testserver")
    assert client.get("/scenarios").status_code == 200


def test_request_id_is_sanitized(client: TestClient):
    response = client.get("/health", headers={"X-Request-ID": "bad id!;drop"})
    assert response.headers["X-Request-ID"] != "bad id!;drop"
    assert len(response.headers["X-Request-ID"]) == 32


def test_repeated_auth_failures_are_throttled(client: TestClient, monkeypatch):
    monkeypatch.setenv("RECALLTRACE_API_KEY", "secret")
    monkeypatch.setenv("RECALLTRACE_AUTH_FAILURE_LIMIT", "1")
    first = client.get("/scenarios", headers={"Authorization": "Bearer wrong"})
    assert first.status_code == 401
    second = client.get("/scenarios", headers={"Authorization": "Bearer wrong"})
    assert second.status_code == 429
    assert second.headers["Retry-After"].isdigit()


def test_invalid_action_configuration_fails_closed(client: TestClient, monkeypatch):
    monkeypatch.setenv("RECALLTRACE_API_KEYS", json.dumps({
        "key": {"principal": "x", "actions": ["superuser"]},
    }))
    assert client.get("/scenarios").status_code == 503


def test_sha256_digest_keys_avoid_plaintext_secrets(client: TestClient, monkeypatch):
    raw = "correct-horse-battery-staple"
    digest = sha256(raw.encode("utf-8")).hexdigest()
    monkeypatch.setenv("RECALLTRACE_API_KEYS", json.dumps({
        f"sha256:{digest}": {"principal": "hashed", "actions": ["read"]},
    }))
    monkeypatch.delenv("RECALLTRACE_API_KEY", raising=False)
    assert client.get("/scenarios").status_code == 401
    allowed = client.get("/scenarios", headers=auth(raw))
    assert allowed.status_code == 200


def test_malformed_sha256_digest_fails_closed(client: TestClient, monkeypatch):
    monkeypatch.setenv("RECALLTRACE_API_KEYS", json.dumps({
        "sha256:nothex": {"principal": "x"},
    }))
    assert client.get("/scenarios").status_code == 503


def test_forwarded_headers_are_limited_to_trusted_proxies(monkeypatch):
    monkeypatch.setenv("RECALLTRACE_TRUST_PROXY", "true")
    monkeypatch.delenv("RECALLTRACE_TRUSTED_PROXIES", raising=False)
    # Legacy behaviour: no list configured means trust the caller.
    assert proxy_is_trusted("203.0.113.9") is True

    monkeypatch.setenv("RECALLTRACE_TRUSTED_PROXIES", "10.0.0.0/8,192.168.0.0/16")
    assert proxy_is_trusted("10.1.2.3") is True
    assert proxy_is_trusted("192.168.4.5") is True
    assert proxy_is_trusted("203.0.113.9") is False
    assert proxy_is_trusted("not-an-ip") is False

    # Malformed configuration fails closed rather than trusting everyone.
    monkeypatch.setenv("RECALLTRACE_TRUSTED_PROXIES", "not-a-network")
    assert proxy_is_trusted("10.1.2.3") is False

    monkeypatch.setenv("RECALLTRACE_TRUST_PROXY", "false")
    assert proxy_is_trusted("10.1.2.3") is False
