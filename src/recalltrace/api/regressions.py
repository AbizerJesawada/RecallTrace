from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from recalltrace.api.memory_proposals import _run
from recalltrace.database import get_database_session
from recalltrace.memory.regression_lifecycle import (
    get_regression_detail,
    reconfirm_regression,
    retire_regression,
)
from recalltrace.memory.regression_schemas import (
    RegressionDetail,
    RegressionReconfirm,
    RegressionResponse,
    RegressionRetire,
)
from recalltrace.memory.regressions import list_regressions
from recalltrace.reliability.security import require_action, require_review_workspace


router = APIRouter(
    prefix="/regression-tests",
    tags=["memory review"],
    dependencies=[Depends(require_review_workspace)],
)
DatabaseSession = Annotated[Session, Depends(get_database_session)]


@router.get("", response_model=list[RegressionResponse])
def read_regressions(
    session: DatabaseSession,
    memory_id: str | None = Query(default=None, min_length=1, max_length=100),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    status: Literal["active", "retired"] | None = None,
) -> list[RegressionResponse]:
    return _run(list_regressions, session, memory_id=memory_id, limit=limit, offset=offset, status=status)


@router.get("/{regression_id}", response_model=RegressionDetail)
def read_regression_detail(regression_id: str, session: DatabaseSession) -> RegressionDetail:
    """Read immutable history and current evidence; perform no inference or writes."""
    return _run(get_regression_detail, session, regression_id)


@router.post("/{regression_id}/retire", response_model=RegressionDetail)
def retire(
    regression_id: str,
    payload: RegressionRetire,
    request: Request,
    session: DatabaseSession,
) -> RegressionDetail:
    require_action(request, "admin")
    return _run(retire_regression, session, regression_id, payload, principal=request.state.principal.name)


@router.post("/{regression_id}/reconfirm", response_model=RegressionDetail)
def reconfirm(
    regression_id: str,
    payload: RegressionReconfirm,
    request: Request,
    session: DatabaseSession,
) -> RegressionDetail:
    require_action(request, "admin")
    return _run(reconfirm_regression, session, regression_id, payload, principal=request.state.principal.name)
