from types import SimpleNamespace
from unittest.mock import MagicMock

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from recalltrace.reliability.service_health import (
    HealthState,
    build_system_health,
    check_ollama_health,
)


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


def test_system_is_healthy_when_services_are_available() -> None:
    database_engine = create_engine("sqlite:///:memory:")
    ollama_client = FakeOllamaClient(
        models=["granite4.2:8b"],
    )

    try:
        health = build_system_health(
            database_engine=database_engine,
            ollama_client=ollama_client,
            required_model="granite4.2:8b",
        )
    finally:
        database_engine.dispose()

    assert health.state is HealthState.OK
    assert health.database.state is HealthState.OK
    assert health.ollama.state is HealthState.OK


def test_missing_model_makes_system_degraded() -> None:
    database_engine = create_engine("sqlite:///:memory:")
    ollama_client = FakeOllamaClient(
        models=["another-model:latest"],
    )

    try:
        health = build_system_health(
            database_engine=database_engine,
            ollama_client=ollama_client,
            required_model="granite4.2:8b",
        )
    finally:
        database_engine.dispose()

    assert health.state is HealthState.DEGRADED
    assert health.database.state is HealthState.OK
    assert health.ollama.state is HealthState.DEGRADED


def test_ollama_failure_does_not_expose_private_details() -> None:
    client = FakeOllamaClient(
        error=RuntimeError(
            "Private Ollama path: C:\\private\\ollama"
        ),
    )

    health = check_ollama_health(
        client,
        required_model="granite4.2:8b",
    )

    assert health.state is HealthState.UNAVAILABLE
    assert health.message == "Ollama connection failed."
    assert "C:\\private" not in health.message


def test_database_failure_makes_system_unavailable() -> None:
    database_engine = MagicMock(spec=Engine)
    database_engine.connect.side_effect = OperationalError(
        "SELECT private_information",
        {},
        Exception("C:\\private\\recalltrace.db"),
    )
    ollama_client = FakeOllamaClient(
        models=["granite4.2:8b"],
    )

    health = build_system_health(
        database_engine=database_engine,
        ollama_client=ollama_client,
        required_model="granite4.2:8b",
    )

    assert health.state is HealthState.UNAVAILABLE
    assert health.database.state is HealthState.UNAVAILABLE
    assert health.ollama.state is HealthState.OK
    assert "C:\\private" not in health.database.message