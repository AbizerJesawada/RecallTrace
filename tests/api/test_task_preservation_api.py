from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from recalltrace.api.decision import get_task_provider
from recalltrace.decision.task_models import TaskRequest, TaskResult, TaskStatus
from recalltrace.decision.task_provider import TaskProviderError
from recalltrace.main import app


class FakeTaskProvider:
    def __init__(self, fail_on_original: bool = False) -> None:
        self.requests: list[TaskRequest] = []
        self.fail_on_original = fail_on_original

    def evaluate(self, request: TaskRequest) -> TaskResult:
        self.requests.append(request)
        version = next(
            item.content
            for item in request.evidence
            if item.evidence_id == "python-version"
        )
        if self.fail_on_original and version == "Python 3.11":
            raise TaskProviderError("Model answer was invalid.")
        return TaskResult(
            task_id=request.task_id,
            status=TaskStatus.ANSWERED,
            answer="Yes" if version == "Python 3.11" else "No",
            reason="Compared the visible Python version with the requirement.",
            used_evidence_ids=("python-version", "library-rule"),
            missing_information=(),
            provider="fake-task",
        )


@pytest.fixture
def provider() -> Iterator[FakeTaskProvider]:
    fake = FakeTaskProvider()
    app.dependency_overrides[get_task_provider] = lambda: fake
    try:
        yield fake
    finally:
        app.dependency_overrides.clear()


def payload() -> dict:
    return {
        "task_id": "library-upgrade",
        "question": "Can this project use NovaLib 5?",
        "evidence": [
            {
                "evidence_id": "python-version",
                "content": "Python 3.11",
                "kind": "memory",
            },
            {
                "evidence_id": "library-rule",
                "content": "NovaLib 5 requires Python 3.11",
                "kind": "fact",
            },
        ],
        "change": {
            "operation": "update",
            "target_evidence_id": "python-version",
            "proposed_content": "Python 3.9",
        },
    }


def test_non_shop_preservation_api(provider: FakeTaskProvider) -> None:
    request_payload = payload()
    request_payload["expected_baseline"] = {
        "status": "answered", "answer": "Yes"
    }
    request_payload["expected_candidate"] = {
        "status": "answered", "answer": "No"
    }

    with TestClient(app) as client:
        response = client.post(
            "/decisions/tasks/preservation-test", json=request_payload
        )

    assert response.status_code == 200
    report = response.json()
    assert report["baseline"]["result"]["answer"] == "Yes"
    assert report["candidate"]["result"]["answer"] == "No"
    assert report["answer_changed"] is True
    assert report["baseline_matches_expected"] is True
    assert report["candidate_matches_expected"] is True
    assert report["correctness_unknown"] is False
    assert report["baseline_checks"]["status"] == "unknown"
    assert provider.requests[0].evidence[0].content == "Python 3.11"
    assert provider.requests[1].evidence[0].content == "Python 3.9"
    assert all(
        not hasattr(item, "expected_candidate")
        for item in provider.requests
    )


def test_api_does_not_call_change_safe_without_an_answer_key(
    provider: FakeTaskProvider,
) -> None:
    with TestClient(app) as client:
        response = client.post(
            "/decisions/tasks/preservation-test", json=payload()
        )

    assert response.status_code == 200
    report = response.json()
    assert report["answer_changed"] is True
    assert report["correctness_unknown"] is True
    assert report["introduced_wrong_answer"] is None


def test_api_rejects_change_to_non_memory_fact(
    provider: FakeTaskProvider,
) -> None:
    request_payload = payload()
    request_payload["change"]["target_evidence_id"] = "library-rule"

    with TestClient(app) as client:
        response = client.post(
            "/decisions/tasks/preservation-test", json=request_payload
        )

    assert response.status_code == 422
    assert provider.requests == []


def test_api_preserves_second_attempt_after_first_failure(
    provider: FakeTaskProvider,
) -> None:
    provider.fail_on_original = True

    with TestClient(app) as client:
        response = client.post(
            "/decisions/tasks/preservation-test", json=payload()
        )

    assert response.status_code == 200
    report = response.json()
    assert report["baseline"]["result"] is None
    assert report["baseline"]["error"] == "Model answer was invalid."
    assert report["candidate"]["result"]["answer"] == "No"
    assert report["answer_changed"] is None
    assert report["correctness_unknown"] is True
