"""RecallTrace FastAPI application."""

from contextlib import asynccontextmanager

import json
import logging
from time import perf_counter
from typing import AsyncIterator, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from recalltrace import __version__
from recalltrace.database import engine, initialize_database
from recalltrace.ops.config import (
    assert_production_ready,
    build_info,
    deployment_summary,
    is_production,
)
from recalltrace.ops.logging import configure_logging
from recalltrace.api.health import router as health_router
from recalltrace.api.memory import router as memory_router
from recalltrace.api.decision import router as decision_router
from recalltrace.api.dependencies import router as dependencies_router
from recalltrace.api.memory_proposals import router as memory_proposals_router
from recalltrace.api.regressions import router as regressions_router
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
from recalltrace.reliability.security import (
    SECURITY_HEADERS,
    active_rate_limiter,
    authenticate,
    auth_failure_limiter,
    client_key,
    configured_auth_failure_limit,
    configured_hsts_seconds,
    configured_max_request_bytes,
    configured_rate_limit,
    content_length,
    host_allowed,
    is_https,
    is_probe_path,
    require_https,
    sanitized_request_id,
)


class HealthResponse(BaseModel):
    """Response returned by the health endpoint."""

    status: Literal["ok"]
    service: str
    version: str


class VersionResponse(BaseModel):
    """Non-secret build metadata for deployment verification."""

    service: str
    version: str
    environment: str
    build_sha: str
    build_time: str


startup_logger = logging.getLogger("recalltrace.startup")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Validate configuration, migrate the database, and release it on shutdown."""

    configure_logging()
    assert_production_ready()
    initialize_database()
    startup_logger.info(json.dumps({"event": "startup", **deployment_summary()}))
    try:
        yield
    finally:
        engine.dispose()
        startup_logger.info(json.dumps({"event": "shutdown"}))


_PRODUCTION = is_production()

app = FastAPI(
    title="RecallTrace API",
    description="Test changes to AI-agent memory before activation.",
    version=__version__,
    lifespan=lifespan,
    # Interactive docs are a local-development convenience. Do not publish the
    # full schema surface in a production deployment.
    docs_url=None if _PRODUCTION else "/docs",
    redoc_url=None if _PRODUCTION else "/redoc",
    openapi_url=None if _PRODUCTION else "/openapi.json",
)

app.include_router(health_router)
app.include_router(memory_router)
app.include_router(working_memory_router)
app.include_router(decision_router)
app.include_router(dependencies_router)
app.include_router(memory_proposals_router)
app.include_router(regressions_router)
app.include_router(agent_router)

request_logger = logging.getLogger("recalltrace.request")
security_logger = logging.getLogger("recalltrace.security")
rate_limiter = active_rate_limiter()


def _harden(response: JSONResponse, request_id: str, *, secure: bool = False) -> JSONResponse:
    response.headers["X-Request-ID"] = request_id
    for name, value in SECURITY_HEADERS.items():
        response.headers[name] = value
    hsts_seconds = configured_hsts_seconds()
    if secure and hsts_seconds:
        response.headers["Strict-Transport-Security"] = (
            f"max-age={hsts_seconds}; includeSubDomains"
        )
    return response


def _reject(
    status_code: int,
    detail: str,
    request_id: str,
    request: Request,
    *,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    security_logger.warning(json.dumps({
        "event": "security_rejection",
        "request_id": request_id,
        "method": request.method,
        "path": request.url.path,
        "status": status_code,
        "detail": detail,
    }))
    return _harden(
        JSONResponse(
            status_code=status_code,
            content={"detail": detail, "request_id": request_id},
            headers=headers,
        ),
        request_id,
        secure=is_https(request),
    )


@app.middleware("http")
async def request_security_and_context(request: Request, call_next):
    """Attach a request ID, enforce transport/auth/limits, and harden responses."""

    request_id = sanitized_request_id(request)
    started = perf_counter()
    if not is_probe_path(request.url.path) and request.method != "OPTIONS":
        if not host_allowed(request):
            return _reject(400, "Request host is not allowed.", request_id, request)
        if require_https() and not is_https(request):
            return _reject(
                426,
                "HTTPS is required.",
                request_id,
                request,
                headers={"Upgrade": "TLS/1.2, HTTP/1.1"},
            )
        maximum = configured_max_request_bytes()
        if maximum and content_length(request) > maximum:
            return _reject(413, "Request payload is too large.", request_id, request)
        limit = configured_rate_limit()
        if limit:
            allowed, retry_after = active_rate_limiter().allow(
                client_key(request), limit
            )
            if not allowed:
                return _reject(
                    429,
                    "Request limit exceeded.",
                    request_id,
                    request,
                    headers={"Retry-After": str(retry_after)},
                )
        try:
            principal = authenticate(request)
        except ValueError:
            # Fail closed on a malformed key configuration.
            return _reject(
                503, "Authentication is misconfigured.", request_id, request
            )
        if principal is None:
            failure_limit = configured_auth_failure_limit()
            if failure_limit:
                allowed, retry_after = auth_failure_limiter().allow(
                    "auth:" + client_key(request), failure_limit
                )
                if not allowed:
                    return _reject(
                        429,
                        "Too many failed authentication attempts.",
                        request_id,
                        request,
                        headers={"Retry-After": str(retry_after)},
                    )
            return _reject(
                401,
                "A valid API key is required.",
                request_id,
                request,
                headers={"WWW-Authenticate": "Bearer"},
            )
        request.state.principal = principal
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    for name, value in SECURITY_HEADERS.items():
        response.headers[name] = value
    hsts_seconds = configured_hsts_seconds()
    if hsts_seconds and is_https(request):
        response.headers["Strict-Transport-Security"] = (
            f"max-age={hsts_seconds}; includeSubDomains"
        )
    principal_name = getattr(getattr(request.state, "principal", None), "name", "probe")
    request_logger.info(json.dumps({
        "event": "request",
        "request_id": request_id,
        "principal": principal_name,
        "method": request.method,
        "path": request.url.path,
        "status": response.status_code,
        "duration_ms": round((perf_counter() - started) * 1000, 2),
    }))
    return response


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
    "/health/live",
    response_model=HealthResponse,
    tags=["system"],
    summary="Check process liveness",
    include_in_schema=False,
)
def liveness() -> HealthResponse:
    """Return ``ok`` whenever the process can serve HTTP (no dependencies)."""

    return health()


@app.get(
    "/health/version",
    response_model=VersionResponse,
    tags=["system"],
    summary="Report build metadata",
)
def version() -> VersionResponse:
    """Return non-secret build metadata for deployment verification."""

    info = build_info()
    return VersionResponse(
        service=info["service"],
        version=info["version"],
        environment=info["environment"],
        build_sha=info["build_sha"],
        build_time=info["build_time"],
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
