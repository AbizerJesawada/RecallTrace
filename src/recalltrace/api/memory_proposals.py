from typing import Annotated, Callable, Literal, TypeVar

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from recalltrace.api.decision import get_task_provider, get_laya_review_advisor
from recalltrace.decision.laya_review import LayaReviewAdvisor
from recalltrace.decision.proposal_advisory import review_saved_proposal
from recalltrace.database import get_database_session
from recalltrace.decision.stored_memory import StoredMemoryConflict
from recalltrace.decision.task_provider import TaskProvider
from recalltrace.memory.proposal_schemas import ProposalCreate, ProposalDecision, ProposalResponse
from recalltrace.memory.proposals import (
    ProposalConflictError, ProposalNotFoundError, approve_proposal, create_proposal,
    get_proposal, list_proposals, reject_proposal, rollback_proposal,
)
from recalltrace.memory.regression_schemas import RegressionCapture, RegressionResponse
from recalltrace.memory.regressions import capture_regression
from recalltrace.reliability.security import require_action, require_review_workspace


router = APIRouter(
    prefix="/memory-proposals", tags=["memory review"],
    dependencies=[Depends(require_review_workspace)],
)
DatabaseSession = Annotated[Session, Depends(get_database_session)]
ProviderDependency = Annotated[TaskProvider, Depends(get_task_provider)]
AdvisorDependency = Annotated[LayaReviewAdvisor | None, Depends(get_laya_review_advisor)]
Result = TypeVar("Result")


def _run(function: Callable[..., Result], *args, **kwargs) -> Result:
    try:
        return function(*args, **kwargs)
    except ProposalNotFoundError as error:
        raise HTTPException(404, str(error)) from error
    except (StoredMemoryConflict, ProposalConflictError) as error:
        raise HTTPException(409, str(error)) from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@router.post("", response_model=ProposalResponse, status_code=201)
def preview_and_save(
    payload: ProposalCreate, request: Request, session: DatabaseSession,
    provider: ProviderDependency,
) -> ProposalResponse:
    """Test exact stored versions and save a pending proposal; active memory is unchanged."""

    require_action(request, "write")
    return _run(create_proposal, session, payload=payload, provider=provider)


@router.get("", response_model=list[ProposalResponse])
def read_proposals(
    session: DatabaseSession,
    status: Literal["pending", "approved", "rejected", "rolled_back"] | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[ProposalResponse]:
    return _run(list_proposals, session, status=status, limit=limit, offset=offset)


@router.get("/{proposal_id}", response_model=ProposalResponse)
def read_proposal(proposal_id: str, session: DatabaseSession) -> ProposalResponse:
    return _run(get_proposal, session, proposal_id)


@router.post("/{proposal_id}/advisory")
def advisory(proposal_id: str, request: Request, session: DatabaseSession, advisor: AdvisorDependency) -> dict:
    """Opt-in Laya advice on aggregate saved flags; no memory writes or task inference."""
    require_action(request, "read")
    proposal = _run(get_proposal, session, proposal_id)
    # Do not hold a database transaction while loading or running a local model.
    session.rollback()
    return review_saved_proposal(proposal, advisor)


@router.post("/{proposal_id}/regressions", response_model=RegressionResponse, status_code=201)
def save_regression(
    proposal_id: str, payload: RegressionCapture, request: Request, session: DatabaseSession,
) -> RegressionResponse:
    """Confirm a reusable answer key without inference or active-memory writes."""

    require_action(request, "admin")
    return _run(capture_regression, session, proposal_id, payload,
                principal=request.state.principal.name)


@router.post("/{proposal_id}/approve", response_model=ProposalResponse)
def approve(
    proposal_id: str, decision: ProposalDecision, request: Request, session: DatabaseSession,
) -> ProposalResponse:
    """Record a human decision and atomically apply a passing, current proposal."""

    require_action(request, "admin")
    return _run(approve_proposal, session, proposal_id, decision)


@router.post("/{proposal_id}/reject", response_model=ProposalResponse)
def reject(
    proposal_id: str, decision: ProposalDecision, request: Request, session: DatabaseSession,
) -> ProposalResponse:
    require_action(request, "admin")
    return _run(reject_proposal, session, proposal_id, decision)


@router.post("/{proposal_id}/rollback", response_model=ProposalResponse)
def rollback(
    proposal_id: str, decision: ProposalDecision, request: Request, session: DatabaseSession,
) -> ProposalResponse:
    """Append restoring versions; refuse to overwrite subsequent memory edits."""

    require_action(request, "admin")
    return _run(rollback_proposal, session, proposal_id, decision)
