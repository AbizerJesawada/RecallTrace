"""RecallTrace FastAPI application."""

from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from recalltrace import __version__
from recalltrace.database import initialize_database
from recalltrace.api.health import router as health_router
from recalltrace.api.memory import router as memory_router
from recalltrace.api.decision import router as decision_router
from recalltrace.api.memory_proposals import router as memory_proposals_router
from recalltrace.api.agent import router as agent_router
from recalltrace.reliability.failure_policy import (
    MemoryFailureCode,
    get_memory_failure_policy,
)
from recalltrace.reliability.failure_response import (
    build_memory_failure_response,
)
from recalltrace.reliability.storage import (
    MemoryStorageUnavailableError,
)
from recalltrace.scenarios.models import ScenarioSummary, ScenarioView
from recalltrace.reliability.audit import (
    AuditOutcome,
    ReliabilityAuditWriteError,
    reliability_audit_log,
)
from recalltrace.scenarios.loader import (
    ScenarioLoadError,
    ScenarioNotFoundError,
    get_scenario_view,
    list_scenario_summaries,
)
from recalltrace.api.working_memory import (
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

app.include_router(health_router)
app.include_router(memory_router)
app.include_router(working_memory_router)
app.include_router(decision_router)
app.include_router(memory_proposals_router)
app.include_router(agent_router)


@app.exception_handler(MemoryStorageUnavailableError)
@app.exception_handler(SQLAlchemyError)
async def handle_memory_storage_failure(
    request: Request,
    _error: Exception,
) -> JSONResponse:
    """Record the failure and return a safe database error response."""

    failure_code = MemoryFailureCode.STORAGE_UNAVAILABLE
    policy = get_memory_failure_policy(failure_code)

    try:
        reliability_audit_log.record(
            failure_code=failure_code,
            operation=f"memory_api_{request.method.lower()}",
            recovery_action=policy.recovery_action,
            retry_count=0,
            outcome=AuditOutcome.FAILED,
        )
    except ReliabilityAuditWriteError:
        # The API must still return a safe response even when
        # the separate audit file cannot be written.
        pass

    return JSONResponse(
        status_code=policy.http_status,
        content=build_memory_failure_response(failure_code),
    )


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
