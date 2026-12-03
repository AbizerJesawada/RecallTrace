"""Tests for the RecallTrace health endpoint."""

import pytest
from fastapi.testclient import TestClient

from recalltrace.main import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_health_returns_service_information(client: TestClient) -> None:
    """The health endpoint identifies a running RecallTrace API."""

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "recalltrace-api",
        "version": "0.1.0",
    }


def test_liveness_and_version_endpoints(client: TestClient) -> None:
    assert client.get("/health/live").json()["status"] == "ok"

    version = client.get("/health/version")
    assert version.status_code == 200
    body = version.json()
    assert body["service"] == "recalltrace-api"
    assert body["version"] == "0.1.0"
    assert body["environment"]
    assert body["build_sha"]
    # Fingerprinting fields stay in logs, not on an unauthenticated endpoint.
    assert "python" not in body and "platform" not in body
