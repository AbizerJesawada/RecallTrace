from typing import Annotated, Any

import ollama
from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, ConfigDict

from recalltrace import __version__
from recalltrace.database import engine
from recalltrace.reliability.service_health import (
    HealthState,
    build_system_health,
)


REQUIRED_OLLAMA_MODEL = "granite4.2:8b"


class ComponentHealthResponse(BaseModel):
    """Health result for one required service."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    state: HealthState
    message: str


class ReadinessResponse(BaseModel):
    """Combined readiness result for RecallTrace."""

    status: HealthState
    service: str
    version: str
    database: ComponentHealthResponse
    ollama: ComponentHealthResponse


router = APIRouter(
    prefix="/health",
    tags=["system"],
)


def get_ollama_client() -> Any:
    """Create a local Ollama client with a short timeout."""

    return ollama.Client(timeout=2.0)


OllamaClientDependency = Annotated[
    Any,
    Depends(get_ollama_client),
]


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    summary="Check dependent service readiness",
)
def readiness(
    response: Response,
    ollama_client: OllamaClientDependency,
) -> ReadinessResponse:
    """Check whether SQLite, Ollama, and Granite are ready."""

    health = build_system_health(
        database_engine=engine,
        ollama_client=ollama_client,
        required_model=REQUIRED_OLLAMA_MODEL,
    )

    if health.state is not HealthState.OK:
        response.status_code = (
            status.HTTP_503_SERVICE_UNAVAILABLE
        )

    return ReadinessResponse(
        status=health.state,
        service="recalltrace-api",
        version=__version__,
        database=(
            ComponentHealthResponse.model_validate(
                health.database
            )
        ),
        ollama=ComponentHealthResponse.model_validate(
            health.ollama
        ),
    )