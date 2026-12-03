"""Subject-scoped API keys: principals can only touch their own subjects."""

from collections.abc import Generator
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from recalltrace.database import Base, get_database_session
from recalltrace.main import app, rate_limiter
from recalltrace.reliability.security import auth_failure_limiter


KEYS = {
    "admin-key": {"principal": "admin"},
    "alice-key": {"principal": "alice", "subjects": ["ORDER-*"]},
    "bob-key": {"principal": "bob", "subjects": ["SHIP-*"]},
}


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    rate_limiter.reset()
    auth_failure_limiter().reset()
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
    rate_limiter.reset()
    auth_failure_limiter().reset()
    engine.dispose()


@pytest.fixture
def keys(monkeypatch):
    monkeypatch.setenv("RECALLTRACE_API_KEYS", json.dumps(KEYS))
    monkeypatch.delenv("RECALLTRACE_API_KEY", raising=False)
    monkeypatch.delenv("RECALLTRACE_RATE_LIMIT", raising=False)
    return KEYS


def auth(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


def add(client: TestClient, key: str, memory_id: str, subject: str) -> None:
    response = client.post("/memories", headers=auth(key), json={
        "memory_id": memory_id,
        "content": f"{subject} fact.",
        "memory_type": "fact",
        "source": "fixture",
        "metadata": {"subject": subject},
    })
    assert response.status_code == 201, response.text


def test_scoped_key_sees_only_its_subjects(client: TestClient, keys):
    add(client, "admin-key", "order-note", "ORDER-003")
    add(client, "admin-key", "ship-note", "SHIP-55")

    response = client.get("/memories", headers=auth("alice-key"))
    assert response.status_code == 200
    assert [item["memory_id"] for item in response.json()] == ["order-note"]

    response = client.get("/memories", headers=auth("bob-key"))
    assert response.status_code == 200
    assert [item["memory_id"] for item in response.json()] == ["ship-note"]


def test_scoped_key_cannot_read_another_subject(client: TestClient, keys):
    add(client, "admin-key", "ship-note", "SHIP-55")
    response = client.get("/memories/ship-note", headers=auth("alice-key"))
    assert response.status_code == 403


def test_scoped_key_cannot_retrieve_another_subject(client: TestClient, keys):
    add(client, "admin-key", "order-note", "ORDER-003")
    payload = {"query": "order fact", "subject": "SHIP-55", "as_of": "2026-09-25"}
    assert client.post("/agent/retrieve", headers=auth("alice-key"),
                       json=payload).status_code == 403
    payload["subject"] = "ORDER-003"
    assert client.post("/agent/retrieve", headers=auth("alice-key"),
                       json=payload).status_code == 200


def test_scoped_key_cannot_create_outside_scope(client: TestClient, keys):
    response = client.post("/memories", headers=auth("alice-key"), json={
        "memory_id": "ship-note",
        "content": "SHIP-55 fact.",
        "memory_type": "fact",
        "source": "fixture",
        "metadata": {"subject": "SHIP-55"},
    })
    assert response.status_code == 403


def test_unscoped_key_still_sees_everything(client: TestClient, keys):
    add(client, "admin-key", "order-note", "ORDER-003")
    add(client, "admin-key", "ship-note", "SHIP-55")
    response = client.get("/memories", headers=auth("admin-key"))
    assert response.status_code == 200
    assert {item["memory_id"] for item in response.json()} == {"order-note", "ship-note"}


def test_malformed_key_configuration_fails_closed(client: TestClient, monkeypatch):
    monkeypatch.setenv("RECALLTRACE_API_KEYS", "{not json")
    response = client.get("/memories")
    assert response.status_code == 503


def test_unknown_key_is_rejected(client: TestClient, keys):
    assert client.get("/memories", headers=auth("nobody")).status_code == 401
