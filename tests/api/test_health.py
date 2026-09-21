"""Tests for the RecallTrace health endpoint."""

from fastapi.testclient import TestClient

from recalltrace.main import app


client = TestClient(app)


def test_health_returns_service_information() -> None:
    """The health endpoint identifies a running RecallTrace API."""

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "recalltrace-api",
        "version": "0.1.0",
    }