"""RecallTrace FastAPI application."""

from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from recalltrace import __version__
from recalltrace.database import initialize_database
from recalltrace.memory_api import router as memory_router
from recalltrace.models import ScenarioSummary, ScenarioView
from recalltrace.scenario_loader import (
    ScenarioLoadError,
    ScenarioNotFoundError,
    get_scenario_view,
    list_scenario_summaries,
)
from recalltrace.working_memory_api import (
    router as working_memory_router,
)

class HealthResponse(BaseModel):
    """Response returned by the health endpoint."""

    status: Literal["ok"]
    service: str
    version: str


app = FastAPI(
    title="RecallTrace API",
    description="Test changes to AI-agent memory before activation.",
    version=__version__,
)

initialize_database()
app.include_router(memory_router)
app.include_router(working_memory_router)

@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["system"],
    summary="Check API health",
)
def health() -> HealthResponse:
    """Return the current API status."""

    return HealthResponse(
        status="ok",
        service="recalltrace-api",
        version=__version__,
    )


@app.get(
    "/scenarios",
    response_model=list[ScenarioSummary],
    tags=["scenarios"],
    summary="List available scenarios",
)
def list_scenarios() -> list[ScenarioSummary]:
    """Return public summaries of all scenarios."""

    try:
        return list_scenario_summaries()
    except ScenarioLoadError as error:
        raise HTTPException(
            status_code=500,
            detail="Scenario data could not be loaded.",
        ) from error


@app.get(
    "/scenarios/{scenario_id}",
    response_model=ScenarioView,
    tags=["scenarios"],
    summary="Get a safe scenario view",
)
def get_scenario(scenario_id: str) -> ScenarioView:
    """Return one scenario without private evaluator information."""

    try:
        return get_scenario_view(scenario_id)
    except ScenarioNotFoundError as error:
        raise HTTPException(
            status_code=404,
            detail=f"Scenario '{scenario_id}' was not found.",
        ) from error
    except ScenarioLoadError as error:
        raise HTTPException(
            status_code=500,
            detail="Scenario data could not be loaded.",
        ) from error