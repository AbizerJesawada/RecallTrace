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