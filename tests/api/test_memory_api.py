from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from recalltrace.database import Base, get_database_session
from recalltrace.main import app
from sqlalchemy.exc import OperationalError

from recalltrace.reliability.storage import (
    MemoryStorageUnavailableError,
)


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=test_engine)

    testing_session = sessionmaker(
        bind=test_engine,
        expire_on_commit=False,
    )

    def override_database_session() -> Generator[Session, None, None]:
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_database_session] = (
        override_database_session
    )

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    test_engine.dispose()


def test_create_and_read_memory(client: TestClient) -> None:
    create_response = client.post(
        "/memories",
        json={
            "memory_id": "return-policy",
            "content": "Returns are allowed within 30 days.",
            "memory_type": "policy",
            "source": "DemoMart policy V2",
            "branch": "active",
        },
    )

    assert create_response.status_code == 201
    assert create_response.json()["version"] == 1
    assert create_response.json()["operation"] == "add"

    read_response = client.get(
        "/memories/return-policy",
        params={"branch": "active"},
    )

    assert read_response.status_code == 200
    assert read_response.json()["content"] == (
        "Returns are allowed within 30 days."
    )


def test_list_memories_by_branch(client: TestClient) -> None:
    active_payload = {
        "memory_id": "return-policy",
        "content": "Trusted active policy",
        "memory_type": "policy",
        "source": "Approved policy",
        "branch": "active",
    }
    candidate_payload = {
        "memory_id": "return-policy",
        "content": "Proposed candidate policy",
        "memory_type": "policy",
        "source": "Repair proposal",
        "branch": "candidate",
    }

    assert client.post(
        "/memories",
        json=active_payload,
    ).status_code == 201

    assert client.post(
        "/memories",
        json=candidate_payload,
    ).status_code == 201

    active_response = client.get(
        "/memories",
        params={"branch": "active"},
    )
    candidate_response = client.get(
        "/memories",
        params={"branch": "candidate"},
    )

    assert active_response.status_code == 200
    assert candidate_response.status_code == 200
    assert active_response.json()[0]["content"] == (
        "Trusted active policy"
    )
    assert candidate_response.json()[0]["content"] == (
        "Proposed candidate policy"
    )


def test_update_preserves_memory_history(client: TestClient) -> None:
    client.post(
        "/memories",
        json={
            "memory_id": "return-policy",
            "content": "Returns are allowed within 45 days.",
            "memory_type": "policy",
            "source": "DemoMart policy V1",
            "branch": "active",
        },
    )

    update_response = client.put(
        "/memories/return-policy",
        json={
            "content": "Returns are allowed within 30 days.",
            "source": "DemoMart policy V2",
            "branch": "active",
        },
    )

    assert update_response.status_code == 200
    assert update_response.json()["version"] == 2
    assert update_response.json()["operation"] == "update"

    history_response = client.get(
        "/memories/return-policy/history",
        params={"branch": "active"},
    )

    assert history_response.status_code == 200

    history = history_response.json()

    assert len(history) == 2
    assert history[0]["version"] == 1
    assert history[0]["content"] == (
        "Returns are allowed within 45 days."
    )
    assert history[1]["version"] == 2
    assert history[1]["content"] == (
        "Returns are allowed within 30 days."
    )


def test_delete_hides_current_but_keeps_history(
    client: TestClient,
) -> None:
    client.post(
        "/memories",
        json={
            "memory_id": "temporary-policy",
            "content": "Temporary policy information",
            "memory_type": "policy",
            "source": "DemoMart",
            "branch": "active",
        },
    )

    delete_response = client.request(
        "DELETE",
        "/memories/temporary-policy",
        json={
            "source": "Removed by administrator",
            "branch": "active",
        },
    )

    assert delete_response.status_code == 200
    assert delete_response.json()["operation"] == "delete"
    assert delete_response.json()["is_deleted"] is True

    current_response = client.get(
        "/memories/temporary-policy",
    )

    assert current_response.status_code == 404

    history_response = client.get(
        "/memories/temporary-policy/history",
    )

    assert history_response.status_code == 200
    assert len(history_response.json()) == 2
    assert history_response.json()[-1]["is_deleted"] is True


def test_duplicate_and_invalid_requests_return_errors(
    client: TestClient,
) -> None:
    payload = {
        "memory_id": "return-policy",
        "content": "Returns are allowed within 30 days.",
        "memory_type": "policy",
        "source": "DemoMart",
        "branch": "active",
    }

    assert client.post(
        "/memories",
        json=payload,
    ).status_code == 201

    duplicate_response = client.post(
        "/memories",
        json=payload,
    )

    assert duplicate_response.status_code == 409

    invalid_response = client.post(
        "/memories",
        json={
            **payload,
            "branch": "unknown",
        },
    )

    assert invalid_response.status_code == 422


def test_unknown_memory_operations_return_404(
    client: TestClient,
) -> None:
    assert client.get(
        "/memories/missing-memory",
    ).status_code == 404

    assert client.get(
        "/memories/missing-memory/history",
    ).status_code == 404

    assert client.put(
        "/memories/missing-memory",
        json={
            "content": "New information",
            "source": "Test",
            "branch": "active",
        },
    ).status_code == 404

    assert client.request(
        "DELETE",
        "/memories/missing-memory",
        json={
            "source": "Test",
            "branch": "active",
        },
    ).status_code == 404


def test_storage_failure_returns_safe_503_response(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_to_add_memory(*args: object, **kwargs: object) -> None:
        raise MemoryStorageUnavailableError(
            "Private database information must not be exposed."
        )

    monkeypatch.setattr(
        "recalltrace.api.memory.add_memory",
        fail_to_add_memory,
    )

    response = client.post(
        "/memories",
        json={
            "memory_id": "return-policy",
            "content": "Returns are allowed within 30 days.",
            "memory_type": "policy",
            "source": "Reliability test",
            "branch": "active",
        },
    )

    assert response.status_code == 503

    error = response.json()["error"]

    assert error["code"] == (
        "memory_storage_unavailable"
    )
    assert error["retryable"] is True
    assert error["maximum_retries"] == 2
    assert error["recovery_action"] == (
        "retry_then_report"
    )
    assert (
        error["may_guess_missing_information"]
        is False
    )
    assert "Private database information" not in (
        response.text
    )


def test_raw_database_error_does_not_expose_sql_details(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_to_list_memories(
        *args: object,
        **kwargs: object,
    ) -> None:
        raise OperationalError(
            "SELECT secret FROM private_table",
            {},
            Exception(
                "C:\\private\\database\\recalltrace.db"
            ),
        )

    monkeypatch.setattr(
        "recalltrace.api.memory.list_current_memories",
        fail_to_list_memories,
    )

    response = client.get("/memories")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == (
        "memory_storage_unavailable"
    )
    assert "SELECT secret" not in response.text
    assert "private_table" not in response.text
    assert "C:\\private" not in response.text