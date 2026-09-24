import pytest
from fastapi.testclient import TestClient

from recalltrace.main import app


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