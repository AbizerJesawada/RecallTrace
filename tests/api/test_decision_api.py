import pytest
from fastapi.testclient import TestClient

from recalltrace.main import app
from recalltrace.api.decision import get_ai_decision_provider
from recalltrace.decision.models import (
    DecisionOutcome,
    DecisionRequest,
    DecisionResult,
)
from recalltrace.decision.ollama_provider import OllamaDecisionError

@pytest.mark.parametrize(
    ("scenario_id", "expected_outcome"),
    [
        ("lost-exception", "reject"),
        ("outdated-context", "reject"),
        ("forgotten-fact", "approve"),
    ],
)
def test_decision_api_uses_real_scenarios(
    scenario_id: str,
    expected_outcome: str,
) -> None:
    with TestClient(app) as client:
        response = client.get(
            f"/decisions/scenarios/{scenario_id}"
        )

    assert response.status_code == 200

    result = response.json()
    assert result["scenario_id"] == scenario_id
    assert result["outcome"] == expected_outcome
    assert result["provider"] == "scenario-rules"
    assert result["reason"]


def test_unknown_scenario_returns_404() -> None:
    with TestClient(app) as client:
        response = client.get(
            "/decisions/scenarios/does-not-exist"
        )

    assert response.status_code == 404

def test_preservation_api_detects_lost_delivery_date() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/decisions/scenarios/"
            "forgotten-fact/preservation-test"
        )

    assert response.status_code == 200

    report = response.json()
    comparison = report["comparison"]
    assessment = report["assessment"]

    assert comparison["baseline"]["outcome"] == "approve"
    assert (
        comparison["candidate"]["outcome"]
        == "request_more_information"
    )
    assert comparison["outcome_changed"] is True
    assert comparison["target_memory_used"] is True
    assert assessment["lost_ability_to_decide"] is True


def test_preservation_api_reports_when_memory_was_not_used() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/decisions/scenarios/"
            "lost-exception/preservation-test"
        )

    assert response.status_code == 200

    report = response.json()
    comparison = report["comparison"]

    assert comparison["outcome_changed"] is False
    assert comparison["target_memory_used"] is False

class FakeAIProvider:
    def __init__(self, fail_on_original: bool = False) -> None:
        self.fail_on_original = fail_on_original

    def evaluate(self, request: DecisionRequest) -> DecisionResult:
        memory = next(
            item.content
            for item in request.evidence
            if item.evidence_id == "MEM-POLICY-V2"
        )
        original = "only when defective" in memory

        if original and self.fail_on_original:
            raise OllamaDecisionError("Incomplete AI answer.")

        return DecisionResult(
            scenario_id=request.scenario_id,
            outcome=(
                DecisionOutcome.REJECT
                if original
                else DecisionOutcome.APPROVE
            ),
            reason="Decision based on visible memory.",
            used_evidence_ids=("MEM-POLICY-V2",),
            missing_information=(),
            confidence=0.9,
            provider="fake-ai",
        )


def test_ai_api_reports_wrong_decision_after_summary() -> None:
    app.dependency_overrides[get_ai_decision_provider] = (
        lambda: FakeAIProvider()
    )

    try:
        with TestClient(app) as client:
            response = client.post(
                "/decisions/scenarios/"
                "lost-exception/ai-preservation-test"
            )

        assert response.status_code == 200
        report = response.json()

        assert report["comparison"]["baseline"]["result"][
            "outcome"
        ] == "reject"
        assert report["comparison"]["candidate"]["result"][
            "outcome"
        ] == "approve"
        assert report["assessment"][
            "introduced_wrong_decision"
        ] is True
    finally:
        app.dependency_overrides.clear()


def test_ai_api_keeps_broken_reply_separate() -> None:
    app.dependency_overrides[get_ai_decision_provider] = (
        lambda: FakeAIProvider(fail_on_original=True)
    )

    try:
        with TestClient(app) as client:
            response = client.post(
                "/decisions/scenarios/"
                "lost-exception/ai-preservation-test"
            )

        assert response.status_code == 200
        report = response.json()

        assert report["comparison"]["baseline"][
            "succeeded"
        ] is False
        assert report["comparison"]["candidate"][
            "succeeded"
        ] is True
        assert report["comparison"]["outcome_changed"] is None
        assert report["assessment"][
            "introduced_wrong_decision"
        ] is None
    finally:
        app.dependency_overrides.clear()