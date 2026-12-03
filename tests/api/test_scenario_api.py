"""Tests for the public scenario API."""

import json

import pytest
from fastapi.testclient import TestClient

from recalltrace.main import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_scenario_list_returns_three_summaries(client: TestClient) -> None:
    """The API should list all available scenarios."""

    response = client.get("/scenarios")

    assert response.status_code == 200

    scenarios = response.json()

    assert len(scenarios) == 3
    assert {item["scenario_id"] for item in scenarios} == {
        "lost-exception",
        "outdated-context",
        "forgotten-fact",
    }


def test_scenario_detail_hides_evaluator_data(client: TestClient) -> None:
    """The detail endpoint must not expose the answer key."""

    response = client.get("/scenarios/lost-exception")

    assert response.status_code == 200

    encoded = json.dumps(response.json())

    assert "evaluator" not in encoded
    assert "expected_baseline_decision" not in encoded
    assert "expected_candidate_decision" not in encoded
    assert "failure_hypothesis" not in encoded


def test_unknown_scenario_returns_404(client: TestClient) -> None:
    """A missing scenario should produce a clear HTTP response."""

    response = client.get("/scenarios/does-not-exist")

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Scenario 'does-not-exist' was not found."
    }