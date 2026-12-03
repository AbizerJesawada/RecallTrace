import json

import pytest
from fastapi.testclient import TestClient

import recalltrace.main as main_module
from recalltrace.main import app
from recalltrace.reliability.storage import (
    MemoryStorageUnavailableError,
)
from recalltrace.reliability.audit import ReliabilityAuditLog


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def raise_storage_error(*args, **kwargs):
    """Simulate a database failure."""

    raise MemoryStorageUnavailableError(
        "Secret database failure information"
    )


def test_database_failure_creates_audit_event(
    client: TestClient,
    monkeypatch,
    tmp_path,
) -> None:
    audit_path = tmp_path / "reliability-audit.jsonl"
    temporary_audit_log = ReliabilityAuditLog(audit_path)

    monkeypatch.setattr(
        main_module,
        "reliability_audit_log",
        temporary_audit_log,
    )
    monkeypatch.setattr(
        "recalltrace.api.memory.add_memory",
        raise_storage_error,
    )

    response = client.post(
        "/memories",
        json={
            "memory_id": "return-policy",
            "content": "Products can be returned within 30 days.",
            "memory_type": "policy",
            "source": "test",
            "branch": "active",
        },
    )

    assert response.status_code == 503
    assert audit_path.exists()

    audit_lines = audit_path.read_text(
        encoding="utf-8"
    ).splitlines()

    assert len(audit_lines) == 1

    event = json.loads(audit_lines[0])

    assert event["failure_code"] == "memory_storage_unavailable"
    assert event["operation"] == "memory_api_post"
    assert event["recovery_action"] == "retry_then_report"
    assert event["retry_count"] == 0
    assert event["outcome"] == "failed"

    audit_text = audit_path.read_text(encoding="utf-8")

    assert "Products can be returned" not in audit_text
    assert "Secret database failure" not in audit_text


def test_api_still_responds_when_audit_file_cannot_be_written(
    client: TestClient,
    monkeypatch,
    tmp_path,
) -> None:
    directory_path = tmp_path / "not-a-file"
    directory_path.mkdir()

    broken_audit_log = ReliabilityAuditLog(directory_path)

    monkeypatch.setattr(
        main_module,
        "reliability_audit_log",
        broken_audit_log,
    )
    monkeypatch.setattr(
        "recalltrace.api.memory.add_memory",
        raise_storage_error,
    )

    response = client.post(
        "/memories",
        json={
            "memory_id": "return-policy",
            "content": "Products can be returned within 30 days.",
            "memory_type": "policy",
            "source": "test",
            "branch": "active",
        },
    )

    assert response.status_code == 503

    response_text = response.text.lower()

    assert "secret database failure" not in response_text
    assert "traceback" not in response_text