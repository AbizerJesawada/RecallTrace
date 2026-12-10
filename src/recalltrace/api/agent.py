"""Local synthetic agent endpoints; no authority to approve or write active facts."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from recalltrace.database import get_database_session
from recalltrace.memory.retrieval import RetrievalRequest, retrieve_context
from recalltrace.decision.memory_agent import AgentRequest, OllamaPlanner, run_memory_agent
from recalltrace.decision.ollama_task_provider import OllamaTaskProvider
from recalltrace.reliability.security import require_action, require_subject_access, require_review_workspace


router = APIRouter(prefix="/agent", tags=["local memory agent"])
DatabaseSession = Annotated[Session, Depends(get_database_session)]


@router.post("/retrieve")
def retrieve(payload: RetrievalRequest, request: Request, session: DatabaseSession) -> dict:
    require_action(request, "read")
    require_subject_access(request, payload.subject)
    try:
        return retrieve_context(session, payload)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


def get_agent_planner(payload: AgentRequest):
    return OllamaPlanner(payload.model)


def get_agent_answerer(payload: AgentRequest):
    return OllamaTaskProvider(model=payload.model)


@router.post("/run")
def run(payload: AgentRequest, request: Request, session: DatabaseSession,
        planner=Depends(get_agent_planner), answerer=Depends(get_agent_answerer)) -> dict:
    require_action(request, "write")
    require_subject_access(request, payload.subject)
    if payload.proposal_cases:
        # The bounded agent can create proposals too; do not bypass the frozen
        # cross-subject review boundary through this alternate entry point.
        require_review_workspace(request)
    return run_memory_agent(session, payload, planner, answerer)
