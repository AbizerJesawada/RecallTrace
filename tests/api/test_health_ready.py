from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

import recalltrace.api.health as health_api_module
from recalltrace.api.health import get_ollama_client
from recalltrace.main import app


class FakeOllamaClient:
    def __init__(
        self,
        *,
        models: list[str] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.models = models or []
        self.error = error

    def list(self) -> SimpleNamespace:
        if self.error is not None:
            raise self.error

        return SimpleNamespace(
            models=[
                SimpleNamespace(model=model)
                for model in self.models
            ]
        )


def test_readiness_is_ok_when_all_services_work(
    monkeypatch,
) -> None:
    test_engine = create_engine("sqlite:///:memory:")
    fake_ollama = FakeOllamaClient(
        models=["granite4.2:8b"],
    )

    monkeypatch.setattr(
        health_api_module,
        "engine",
        test_engine,
    )
    app.dependency_overrides[get_ollama_client] = (
        lambda: fake_ollama
    )

    try:
        with TestClient(app) as client:
            response = client.get("/health/ready")
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()

    assert response.status_code == 200

    body = response.json()

    assert body["status"] == "ok"
    assert body["database"]["state"] == "ok"
    assert body["ollama"]["state"] == "ok"


def test_missing_model_returns_degraded_readiness(
    monkeypatch,
) -> None:
    test_engine = create_engine("sqlite:///:memory:")
    fake_ollama = FakeOllamaClient(
        models=["another-model:latest"],
    )

    monkeypatch.setattr(
        health_api_module,
        "engine",
        test_engine,
    )
    app.dependency_overrides[get_ollama_client] = (
        lambda: fake_ollama
    )

    try:
        with TestClient(app) as client:
            response = client.get("/health/ready")
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()

    assert response.status_code == 503

    body = response.json()

    assert body["status"] == "degraded"
    assert body["database"]["state"] == "ok"
    assert body["ollama"]["state"] == "degraded"


def test_database_failure_returns_unavailable_readiness(
    monkeypatch,
) -> None:
    failed_engine = MagicMock(spec=Engine)
    failed_engine.connect.side_effect = OperationalError(
        "SELECT private_information",
        {},
        Exception("C:\\private\\recalltrace.db"),
    )
    fake_ollama = FakeOllamaClient(
        models=["granite4.2:8b"],
    )

    monkeypatch.setattr(
        health_api_module,
        "engine",
        failed_engine,
    )
    app.dependency_overrides[get_ollama_client] = (
        lambda: fake_ollama
    )

    try:
        with TestClient(app) as client:
            response = client.get("/health/ready")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503

    body = response.json()

    assert body["status"] == "unavailable"
    assert body["database"]["state"] == "unavailable"
    assert body["ollama"]["state"] == "ok"
    assert "private_information" not in response.text
    assert "C:\\private" not in response.text