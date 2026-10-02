from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from recalltrace.api.decision import get_task_provider
from recalltrace.database import Base, get_database_session
from recalltrace.decision.task_models import TaskResult, TaskStatus
from recalltrace.main import app
from recalltrace.memory.store import add_memory
from recalltrace.reliability.storage import MemoryStorageUnavailableError


class FakeProvider:
    def evaluate(self, request):
        note = next(item for item in request.evidence if item.evidence_id == "python-version")
        return TaskResult(
            request.task_id, TaskStatus.ANSWERED,
            "Yes" if "3.11" in note.content else "No",
            "Read the supplied version.", (note.evidence_id,), (), "synthetic",
        )


@pytest.fixture
def client() -> Iterator[TestClient]:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine, expire_on_commit=False)
    with sessions() as session:
        add_memory(session, memory_id="python-version", content="Python 3.11", memory_type="project", source="fixture")
    def database():
        with sessions() as session:
            yield session
    app.dependency_overrides[get_database_session] = database
    app.dependency_overrides[get_task_provider] = lambda: FakeProvider()
    try:
        with TestClient(app) as connection:
            yield connection
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def payload():
    key = {"status": "answered", "answer": "Yes", "author": "tester", "source": "synthetic case"}
    return {
        "author": "developer",
        "change": {
            "operation": "update", "memory_id": "python-version", "expected_version": 1,
            "content": "Python 3.11 (confirmed)", "source": "human review",
        },
        "cases": [{
            "task_id": "setup", "question": "Can the library run?",
            "memories": [{"memory_id": "python-version", "version": 1}],
            "expected_baseline": key, "expected_candidate": key,
        }],
    }


def decision():
    return {"reviewer": "human", "reason": "Reviewed the snapshots and report."}


def test_complete_preview_approve_and_rollback_api(client):
    saved = client.post("/memory-proposals", json=payload())
    assert saved.status_code == 201
    body = saved.json()
    proposal_id = body["proposal_id"]
    assert body["report"]["review"]["status"] == "ready_for_review"
    assert client.get("/memories/python-version").json()["version"] == 1
    assert client.get(f"/memory-proposals/{proposal_id}").json()["snapshot"] == body["snapshot"]
    assert len(client.get("/memory-proposals", params={"status": "pending"}).json()) == 1
    approved = client.post(f"/memory-proposals/{proposal_id}/approve", json=decision())
    assert approved.status_code == 200
    assert client.get("/memories/python-version").json()["version"] == 2
    repeated = client.post(f"/memory-proposals/{proposal_id}/approve", json=decision())
    assert repeated.json()["applied_versions"] == approved.json()["applied_versions"]
    result = client.post(f"/memory-proposals/{proposal_id}/rollback", json=decision())
    assert result.status_code == 200
    assert result.json()["status"] == "rolled_back"
    assert client.get("/memories/python-version").json()["content"] == "Python 3.11"
    assert client.get("/memories/python-version").json()["version"] == 3


def test_stale_version_and_later_admin_edit_return_conflicts(client):
    data = payload()
    data["change"]["expected_version"] = 2
    assert client.post("/memory-proposals", json=data).status_code == 409
    saved = client.post("/memory-proposals", json=payload()).json()
    client.put("/memories/python-version", json={"content": "Python 3.9", "source": "local admin"})
    response = client.post(f"/memory-proposals/{saved['proposal_id']}/approve", json=decision())
    assert response.status_code == 409
    assert client.get("/memories/python-version").json()["content"] == "Python 3.9"


def test_harmful_and_unknown_reports_cannot_be_applied(client):
    data = payload()
    data["change"]["content"] = "Python 3.9"
    saved = client.post("/memory-proposals", json=data).json()
    assert saved["report"]["review"]["status"] == "harmful"
    assert client.post(f"/memory-proposals/{saved['proposal_id']}/approve", json=decision()).status_code == 409
    data = payload()
    data["cases"][0].pop("expected_candidate")
    saved = client.post("/memory-proposals", json=data).json()
    assert saved["report"]["review"]["status"] == "inconclusive"
    assert client.post(f"/memory-proposals/{saved['proposal_id']}/approve", json=decision()).status_code == 409


def test_reject_missing_ids_and_invalid_contracts(client):
    saved = client.post("/memory-proposals", json=payload()).json()
    proposal_id = saved["proposal_id"]
    assert client.post(f"/memory-proposals/{proposal_id}/reject", json=decision()).json()["status"] == "rejected"
    assert client.post(f"/memory-proposals/{proposal_id}/approve", json=decision()).status_code == 409
    assert client.get("/memory-proposals/absent").status_code == 404
    assert client.post("/memory-proposals/absent/rollback", json=decision()).status_code == 404
    data = payload()
    data["cases"][0]["memories"][0]["content"] = "A fabricated memory"
    assert client.post("/memory-proposals", json=data).status_code == 422
    assert client.post(f"/memory-proposals/{proposal_id}/reject", json={"reviewer": " ", "reason": " "}).status_code == 422


def test_disabled_local_admin_path_still_allows_reviewed_application(client, monkeypatch):
    monkeypatch.setenv("RECALLTRACE_ENABLE_ADMIN_WRITES", "false")
    assert client.post("/memories", json={"memory_id": "new", "content": "fact", "memory_type": "fact", "source": "test"}).status_code == 403
    assert client.put("/memories/python-version", json={"content": "fact", "source": "test"}).status_code == 403
    assert client.request("DELETE", "/memories/python-version", json={"source": "test"}).status_code == 403
    saved = client.post("/memory-proposals", json=payload()).json()
    assert client.post(f"/memory-proposals/{saved['proposal_id']}/approve", json=decision()).status_code == 200


def test_proposal_storage_failure_returns_safe_503(client, monkeypatch):
    def unavailable(*args, **kwargs):
        raise MemoryStorageUnavailableError("Private database path and SQL.")
    monkeypatch.setattr("recalltrace.api.memory_proposals.create_proposal", unavailable)
    response = client.post("/memory-proposals", json=payload())
    assert response.status_code == 503
    assert "Private database" not in response.text


def test_list_input_bounds_and_status_validation(client):
    assert client.get("/memory-proposals", params={"limit": 1000}).status_code == 422
    assert client.get("/memory-proposals", params={"offset": -1}).status_code == 422
    assert client.get("/memory-proposals", params={"status": "unknown"}).status_code == 422
