from collections.abc import Iterator
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from recalltrace.api.decision import (
    get_laya_review_advisor,
    get_task_provider,
)
from recalltrace.decision.laya_review import LayaReviewAdvisor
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


def suite_payload() -> dict:
    first = payload()
    first.pop("change")
    first["evidence"][0].update({
        "subject": "python-version",
        "source_id": "pyproject.toml",
        "version": 2,
    })
    first["expected_baseline"] = {
        "status": "answered", "answer": "Yes"
    }
    first["expected_candidate"] = {
        "status": "answered", "answer": "No"
    }
    second = deepcopy(first)
    second["task_id"] = "setup-guide"
    second["question"] = "Does the project use Python 3.11?"
    return {"change": payload()["change"], "cases": [first, second]}


def test_suite_api_reports_sources_and_review(
    provider: FakeTaskProvider,
) -> None:
    with TestClient(app) as client:
        response = client.post(
            "/decisions/tasks/preservation-suite", json=suite_payload()
        )

    assert response.status_code == 200
    suite = response.json()
    assert len(suite["reports"]) == 2
    assert suite["changed_answer_count"] == 2
    assert suite["failed_attempt_count"] == 0
    assert suite["review"]["status"] == "ready_for_review"
    cited = suite["reports"][0]["baseline_evidence"]["cited"][0]
    assert cited["source_id"] == "pyproject.toml"
    assert cited["version"] == 2
    candidate_cited = suite["reports"][0]["candidate_evidence"]["cited"][0]
    assert candidate_cited["proposed"] is True
    assert candidate_cited["source_id"] is None
    assert len(provider.requests) == 4


def test_suite_api_flags_stale_evidence_for_review(
    provider: FakeTaskProvider,
) -> None:
    request_payload = suite_payload()
    request_payload["cases"][0]["evidence"][0]["state"] = "stale"

    with TestClient(app) as client:
        response = client.post(
            "/decisions/tasks/preservation-suite", json=request_payload
        )

    assert response.status_code == 200
    suite = response.json()
    assert suite["review"]["status"] == "inconclusive"
    warnings = suite["reports"][0]["baseline_evidence"]["warnings"]
    assert any(item["kind"] == "stale" for item in warnings)


def test_invalid_suite_is_rejected_before_model_calls(
    provider: FakeTaskProvider,
) -> None:
    request_payload = suite_payload()
    request_payload["cases"][1]["evidence"][0]["kind"] = "fact"

    with TestClient(app) as client:
        response = client.post(
            "/decisions/tasks/preservation-suite", json=request_payload
        )

    assert response.status_code == 422
    assert provider.requests == []


class FakeLayaRunner:
    def predict(self, state, questions):
        assert "case_count" in state
        assert "review_priority" in questions
        return {
            "answers": {
                "review_priority": {
                    "choice": "high",
                    "answer_confidence": 0.74,
                }
            }
        }


def test_laya_endpoint_keeps_the_deterministic_gate(
    provider: FakeTaskProvider,
) -> None:
    app.dependency_overrides[get_laya_review_advisor] = (
        lambda: LayaReviewAdvisor(runner=FakeLayaRunner())
    )

    with TestClient(app) as client:
        response = client.post(
            "/decisions/tasks/preservation-suite/laya-review",
            json=suite_payload(),
        )

    assert response.status_code == 200
    body = response.json()
    assert body["suite"]["review"]["status"] == "ready_for_review"
    assert body["laya"]["succeeded"] is True
    assert body["laya"]["signal"]["priority"] == "high"
    assert body["laya"]["signal"]["answer_confidence"] == 0.74
    assert body["effective_review_priority"] == "high"


def test_laya_endpoint_reports_unconfigured_model_without_losing_suite(
    provider: FakeTaskProvider,
) -> None:
    app.dependency_overrides[get_laya_review_advisor] = lambda: None

    with TestClient(app) as client:
        response = client.post(
            "/decisions/tasks/preservation-suite/laya-review",
            json=suite_payload(),
        )

    assert response.status_code == 200
    body = response.json()
    assert body["suite"]["review"]["status"] == "ready_for_review"
    assert body["laya"]["succeeded"] is False
    assert body["laya"]["signal"] is None
    assert body["effective_review_priority"] == "medium"


class LowLayaRunner:
    def predict(self, state, questions):
        return {"answers": {"review_priority": {
            "choice": "low", "answer_confidence": 0.99,
        }}}


def test_harmful_suite_is_urgent_even_when_laya_says_low(
    provider: FakeTaskProvider,
) -> None:
    request_payload = suite_payload()
    for case in request_payload["cases"]:
        case["expected_candidate"]["answer"] = "Yes"
    app.dependency_overrides[get_laya_review_advisor] = (
        lambda: LayaReviewAdvisor(runner=LowLayaRunner())
    )
    with TestClient(app) as client:
        response = client.post(
            "/decisions/tasks/preservation-suite/laya-review",
            json=request_payload,
        )
    assert response.status_code == 200
    body = response.json()
    assert body["suite"]["review"]["status"] == "harmful"
    assert body["laya"]["signal"]["priority"] == "low"
    assert body["effective_review_priority"] == "high"
