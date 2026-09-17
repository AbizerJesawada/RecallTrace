"""RecallTrace FastAPI application."""

from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from recalltrace import __version__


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