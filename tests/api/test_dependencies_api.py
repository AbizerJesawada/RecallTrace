"""API tests for the forgetting-impact dependency endpoint."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from recalltrace.database import Base, get_database_session
from recalltrace.main import app


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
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
    engine.dispose()


def add(client: TestClient, memory_id: str, content: str, fact_key: str) -> None:
    response = client.post("/memories", json={
        "memory_id": memory_id,
        "content": content,
        "memory_type": "fact",
        "source": "fixture",
        "metadata": {"subject": "ORDER-003", "fact_key": fact_key},
    })
    assert response.status_code == 201, response.text


def test_required_fact_key_identifies_the_load_bearing_note(client: TestClient):
    add(client, "delivery", "ORDER-003 was delivered on 2026-09-05.", "delivery-date")
    add(client, "window", "ORDER-003 return window is 30 days.", "return-window")
    response = client.post("/decision/dependencies", json={
        "query": "When was ORDER-003 delivered?",
        "subject": "ORDER-003",
        "as_of": "2026-09-25",
        "required_fact_keys": ["delivery-date"],
    })
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["baseline_covered"] is True
    assert body["retrieval"]["evidence_ids"] == ["delivery"]
    assert body["dependency"]["load_bearing"] == ["delivery"]
    assert body["dependency"]["fragility"] == 1.0
    assert body["dependency"]["minimal_supporting_sets"] == [["delivery"]]
    # Match explanations are exposed for inspection.
    trace = {item["memory_id"]: item for item in body["retrieval"]["trace"]}
    assert "deliver" in trace["delivery"]["content_terms"]


def test_missing_fact_key_reports_an_uncovered_baseline(client: TestClient):
    add(client, "delivery", "ORDER-003 was delivered on 2026-09-05.", "delivery-date")
    response = client.post("/decision/dependencies", json={
        "query": "When was ORDER-003 delivered?",
        "subject": "ORDER-003",
        "as_of": "2026-09-25",
        "required_fact_keys": ["customs-code"],
    })
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["baseline_covered"] is False
    assert body["dependency"]["load_bearing"] == []
    assert body["dependency"]["minimal_supporting_sets"] == [[]]


def test_duplicate_fact_keys_make_a_note_redundant(client: TestClient):
    # Different fact-key strings avoid the conflict detector, but both still
    # carry the required terms, so either one can answer.
    add(client, "delivery-a", "ORDER-003 delivered 2026-09-05 per depot.", "delivery-date")
    add(client, "delivery-b", "ORDER-003 delivery date is 2026-09-05.", "delivery-date-confirmed")
    response = client.post("/decision/dependencies", json={
        "query": "When was ORDER-003 delivered?",
        "subject": "ORDER-003",
        "as_of": "2026-09-25",
        "required_fact_keys": ["delivery-date"],
    })
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["baseline_covered"] is True
    dependency = body["dependency"]
    # Either duplicate alone is sufficient, so neither is a single point of failure.
    assert len(dependency["sufficient_alone"]) >= 1
    assert dependency["load_bearing"] == []
    assert len(dependency["redundant"]) == len(dependency["evidence_ids"])


def test_invalid_request_is_rejected(client: TestClient):
    response = client.post("/decision/dependencies", json={
        "query": "x", "subject": "ORDER-003", "as_of": "2026-09-25",
        "required_fact_keys": [],
    })
    assert response.status_code == 422
