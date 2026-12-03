"""Forgetting-impact preview: which notes keep a required fact answerable?

Given a subject, a query, and the fact keys needed to answer it, this endpoint
retrieves the current context and then ablates each note to show whether the
required facts would still be covered. It is a deterministic, context-level
analysis over the retrieved set, not a re-run of retrieval or a live-model claim.
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from recalltrace.database import get_database_session
from recalltrace.decision.dependency import analyze_dependencies
from recalltrace.decision.task_models import TaskEvidence, TaskRequest, TaskResult, TaskStatus
from recalltrace.memory.normalization import normalize_terms
from recalltrace.memory.retrieval import RetrievalRequest, retrieve_context
from recalltrace.reliability.security import require_action, require_subject_access


router = APIRouter(prefix="/decision", tags=["decision dependency"])
DatabaseSession = Annotated[Session, Depends(get_database_session)]


class DependencyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    query: str = Field(min_length=1, max_length=2000)
    subject: str = Field(min_length=1, max_length=100)
    as_of: date
    required_fact_keys: list[str] = Field(min_length=1)
    retrieval_limit: int = Field(default=5, ge=1, le=20)
    context_characters: int = Field(default=4000, ge=1, le=20000)


def _present(evidence: tuple[TaskEvidence, ...]) -> set[str]:
    if not evidence:
        return set()
    return set().union(*(normalize_terms(item.fact_key or "") for item in evidence))


def _covered(required: list[frozenset[str]], evidence: tuple[TaskEvidence, ...]) -> bool:
    present = _present(evidence)
    return all(terms <= present for terms in required)


@router.post("/dependencies")
def dependencies(payload: DependencyRequest, request: Request, session: DatabaseSession) -> dict:
    require_action(request, "read")
    require_subject_access(request, payload.subject)
    try:
        retrieval = retrieve_context(session, RetrievalRequest(
            query=payload.query, subject=payload.subject, as_of=payload.as_of,
            limit=payload.retrieval_limit, context_characters=payload.context_characters,
        ))
    except ValueError as error:
        raise HTTPException(422, str(error)) from error

    evidence = tuple(TaskEvidence(**item) for item in retrieval["evidence"])
    required = [frozenset(normalize_terms(key)) for key in payload.required_fact_keys]

    class FactKeyOracle:
        """Answerable only while every required fact key is still present."""

        def evaluate(self, request: TaskRequest) -> TaskResult:
            if _covered(required, request.evidence):
                return TaskResult(request.task_id, TaskStatus.ANSWERED, "covered",
                                  "Required fact keys are present in the context.",
                                  (), (), "fact-key-oracle")
            missing = tuple(sorted(
                key for key, terms in zip(payload.required_fact_keys, required)
                if not terms <= _present(request.evidence)
            )) or ("required-fact-key",)
            return TaskResult(request.task_id, TaskStatus.NEEDS_INFORMATION, None,
                              "A required fact key is unavailable.", (), missing,
                              "fact-key-oracle")

    oracle = FactKeyOracle()
    dependency = analyze_dependencies(
        f"{payload.subject}:{payload.query}", evidence,
        lambda subset: oracle.evaluate(TaskRequest(
            f"{payload.subject}:{payload.query}", payload.query, subset)),
    )
    return {
        "query": payload.query,
        "subject": payload.subject,
        "required_fact_keys": payload.required_fact_keys,
        "baseline_covered": _covered(required, evidence),
        "retrieval": {
            "hits": retrieval["hits"],
            "evidence_ids": [item["evidence_id"] for item in retrieval["evidence"]],
            "ranking": retrieval["ranking"],
            "trace": retrieval["trace"],
        },
        "dependency": dependency.as_dict(),
    }
