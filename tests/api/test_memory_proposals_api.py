from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from recalltrace.api.decision import get_task_provider, get_laya_review_advisor
from recalltrace.decision.laya_review import LayaReviewSignal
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


def test_production_defaults_to_no_direct_admin_writes(monkeypatch):
    from fastapi import HTTPException
    from recalltrace.api.memory import require_local_admin_writes

    monkeypatch.setenv("RECALLTRACE_ENV", "production")
    monkeypatch.delenv("RECALLTRACE_ENABLE_ADMIN_WRITES", raising=False)
    with pytest.raises(HTTPException) as error:
        require_local_admin_writes()
    assert error.value.status_code == 403

    monkeypatch.setenv("RECALLTRACE_ENABLE_ADMIN_WRITES", "true")
    require_local_admin_writes()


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


def test_structured_feedback_roundtrips_and_replay_does_not_replace_it(client):
    saved = client.post("/memory-proposals", json=payload()).json()
    url = f"/memory-proposals/{saved['proposal_id']}/reject"
    response = client.post(url, json={**decision(), "feedback_category": "source_quality"})
    assert response.status_code == 200
    event = response.json()["audit"][-1]
    assert event["feedback_category"] == "source_quality"
    assert event["reason"] == decision()["reason"]
    repeated = client.post(url, json={**decision(), "feedback_category": "privacy"}).json()
    assert repeated["audit"] == response.json()["audit"]
    assert client.get("/memories/python-version").json()["version"] == 1


def test_feedback_validation_and_legacy_decisions(client):
    saved = client.post("/memory-proposals", json=payload()).json()
    url = f"/memory-proposals/{saved['proposal_id']}/approve"
    assert client.post(url, json={**decision(), "feedback_category": "invented"}).status_code == 422
    result = client.post(url, json=decision()).json()
    assert result["audit"][-1]["feedback_category"] is None
    assert result["audit"][-1]["reason"] == decision()["reason"]


def test_advisory_unavailable_does_not_rerun_provider_or_write_memory(client):
    saved = client.post("/memory-proposals", json=payload()).json()
    def no_inference():
        raise AssertionError("Saved advisory must not use the task provider.")
    app.dependency_overrides[get_task_provider] = no_inference
    app.dependency_overrides[get_laya_review_advisor] = lambda: None
    url = f"/memory-proposals/{saved['proposal_id']}/advisory"
    result = client.post(url).json()
    assert result["laya"]["signal"] is None
    assert result["authorizes_application"] is False
    assert result["report_hash"] == saved["report_hash"]
    assert client.get(f"/memory-proposals/{saved['proposal_id']}").json() == saved
    assert client.get("/memories/python-version").json()["version"] == 1
    assert client.post("/memory-proposals/missing/advisory").status_code == 404


def test_laya_sees_flags_not_private_text_and_cannot_lower_harmful_gate(client):
    class Advisor:
        def assess_state(self, state):
            assert "introduced_wrong_answer_count" in state
            assert "Python 3.11" not in state
            assert "Can the library run?" not in state
            return LayaReviewSignal("low", .99)
    app.dependency_overrides[get_laya_review_advisor] = lambda: Advisor()
    data = payload(); data["change"]["content"] = "Python 3.9"
    saved = client.post("/memory-proposals", json=data).json()
    result = client.post(f"/memory-proposals/{saved['proposal_id']}/advisory").json()
    assert result["laya"]["signal"]["priority"] == "low"
    assert result["effective_review_priority"] == "high"
    assert client.post(f"/memory-proposals/{saved['proposal_id']}/approve", json=decision()).status_code == 409


def test_failed_advisory_retains_report_and_masks_internal_error(client):
    class Advisor:
        def assess_state(self, state):
            raise RuntimeError("private checkpoint directory")
    app.dependency_overrides[get_laya_review_advisor] = lambda: Advisor()
    saved = client.post("/memory-proposals", json=payload()).json()
    response = client.post(f"/memory-proposals/{saved['proposal_id']}/advisory")
    assert response.status_code == 200
    assert response.json()["laya"]["succeeded"] is False
    assert "private checkpoint" not in response.text
    assert client.get(f"/memory-proposals/{saved['proposal_id']}").json() == saved


def test_feedback_on_apply_and_restore_is_audited_atomically(client):
    saved = client.post("/memory-proposals", json=payload()).json()
    base = f"/memory-proposals/{saved['proposal_id']}"
    approved = client.post(base + "/approve", json={**decision(), "feedback_category": "correctness"}).json()
    assert approved["audit"][-1]["feedback_category"] == "correctness"
    restored = client.post(base + "/rollback", json={**decision(), "feedback_category": "other"}).json()
    assert restored["audit"][-1]["feedback_category"] == "other"
    assert client.get("/memories/python-version").json()["version"] == 3
