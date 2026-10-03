"""Local synthetic agent endpoints; no authority to approve or write active facts."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from recalltrace.database import get_database_session
from recalltrace.memory.retrieval import RetrievalRequest, retrieve_context
from recalltrace.decision.memory_agent import AgentRequest, OllamaPlanner, run_memory_agent
from recalltrace.decision.ollama_task_provider import OllamaTaskProvider


router = APIRouter(prefix="/agent", tags=["local memory agent"])
DatabaseSession = Annotated[Session, Depends(get_database_session)]


@router.post("/retrieve")
def retrieve(payload: RetrievalRequest, session: DatabaseSession) -> dict:
    try:
        return retrieve_context(session, payload)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


def get_agent_planner(payload: AgentRequest):
    return OllamaPlanner(payload.model)


def get_agent_answerer(payload: AgentRequest):
    return OllamaTaskProvider(model=payload.model)


@router.post("/run")
def run(payload: AgentRequest, session: DatabaseSession,
        planner=Depends(get_agent_planner), answerer=Depends(get_agent_answerer)) -> dict:
    return run_memory_agent(session, payload, planner, answerer)
