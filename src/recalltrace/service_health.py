from dataclasses import dataclass
from enum import Enum
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError


class HealthState(str, Enum):
    OK = "ok"
    DEGRADED = "degraded"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True, slots=True)
class ComponentHealth:
    name: str
    state: HealthState
    message: str


@dataclass(frozen=True, slots=True)
class SystemHealth:
    state: HealthState
    database: ComponentHealth
    ollama: ComponentHealth


def check_database_health(
    database_engine: Engine,
) -> ComponentHealth:
    """Check whether SQLite can answer a simple query."""

    try:
        with database_engine.connect() as connection:
            result = connection.execute(
                text("SELECT 1")
            ).scalar_one()
    except SQLAlchemyError:
        return ComponentHealth(
            name="sqlite",
            state=HealthState.UNAVAILABLE,
            message="Database connection failed.",
        )

    if result != 1:
        return ComponentHealth(
            name="sqlite",
            state=HealthState.UNAVAILABLE,
            message="Database health check failed.",
        )

    return ComponentHealth(
        name="sqlite",
        state=HealthState.OK,
        message="Database connection succeeded.",
    )


def check_ollama_health(
    ollama_client: Any,
    *,
    required_model: str,
) -> ComponentHealth:
    """Check Ollama and confirm the required model exists."""

    try:
        response = ollama_client.list()
        models = getattr(response, "models", [])

        available_models = {
            getattr(model, "model", None)
            for model in models
        }
    except Exception:
        return ComponentHealth(
            name="ollama",
            state=HealthState.UNAVAILABLE,
            message="Ollama connection failed.",
        )

    if required_model not in available_models:
        return ComponentHealth(
            name="ollama",
            state=HealthState.DEGRADED,
            message="Required Ollama model is unavailable.",
        )

    return ComponentHealth(
        name="ollama",
        state=HealthState.OK,
        message="Ollama and the required model are available.",
    )


def build_system_health(
    *,
    database_engine: Engine,
    ollama_client: Any,
    required_model: str,
) -> SystemHealth:
    """Create the combined RecallTrace health result."""

    database = check_database_health(database_engine)
    ollama = check_ollama_health(
        ollama_client,
        required_model=required_model,
    )

    if database.state is HealthState.UNAVAILABLE:
        overall_state = HealthState.UNAVAILABLE
    elif ollama.state is not HealthState.OK:
        overall_state = HealthState.DEGRADED
    else:
        overall_state = HealthState.OK

    return SystemHealth(
        state=overall_state,
        database=database,
        ollama=ollama,
    )