import os
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from recalltrace.database import get_database_session
from recalltrace.memory.metadata import read_metadata
from recalltrace.ops.config import is_production
from recalltrace.memory.schemas import (
    MemoryBranch,
    MemoryCreateRequest,
    MemoryDeleteRequest,
    MemoryResponse,
    MemoryUpdateRequest,
)
from recalltrace.memory.store import (
    MemoryAlreadyExistsError,
    MemoryNotFoundError,
    add_memory,
    delete_memory,
    get_current_memory,
    get_memory_history,
    list_current_memories,
    update_memory,
)
from recalltrace.reliability.security import (
    require_action,
    require_subject_access,
    subject_allowed,
)


router = APIRouter(
    prefix="/memories",
    tags=["memories"],
)

DatabaseSession = Annotated[
    Session,
    Depends(get_database_session),
]


def require_local_admin_writes() -> None:
    """Legacy CRUD is an explicit local admin path, not a reviewed agent write.

    Production defaults to disabled so a deployment cannot bypass proposal and
    regression review by accident. Local development keeps the historical
    default unless the operator opts out explicitly.
    """

    default = "false" if is_production() else "true"
    if os.getenv("RECALLTRACE_ENABLE_ADMIN_WRITES", default).strip().lower() != "true":
        raise HTTPException(403, "Direct admin writes are disabled; use memory proposals.")


def _principal(request: Request):
    return getattr(request.state, "principal", None)


def _require_row_access(request: Request, row) -> None:
    require_subject_access(request, read_metadata(row).subject)


@router.post(
    "",
    response_model=MemoryResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_local_admin_writes)],
    summary="Local admin: create memory without review",
)
def create_memory(
    request: MemoryCreateRequest,
    http_request: Request,
    session: DatabaseSession,
) -> MemoryResponse:
    require_action(http_request, "admin")
    require_subject_access(http_request, request.metadata.subject if request.metadata else None)
    try:
        row = add_memory(
            session,
            memory_id=request.memory_id,
            content=request.content,
            memory_type=request.memory_type,
            source=request.source,
            branch=request.branch.value,
            metadata=request.metadata,
        )
    except MemoryAlreadyExistsError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    return MemoryResponse.from_row(row)


@router.get(
    "",
    response_model=list[MemoryResponse],
)
def read_memories(
    request: Request,
    session: DatabaseSession,
    branch: MemoryBranch = MemoryBranch.ACTIVE,
) -> list[MemoryResponse]:
    rows = list_current_memories(
        session,
        branch=branch.value,
    )
    principal = _principal(request)
    return [
        MemoryResponse.from_row(row)
        for row in rows
        if subject_allowed(principal, read_metadata(row).subject)
    ]


@router.get(
    "/{memory_id}/history",
    response_model=list[MemoryResponse],
)
def read_memory_history(
    memory_id: str,
    request: Request,
    session: DatabaseSession,
    branch: MemoryBranch = MemoryBranch.ACTIVE,
) -> list[MemoryResponse]:
    rows = get_memory_history(
        session,
        memory_id=memory_id,
        branch=branch.value,
    )

    if not rows:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Memory '{memory_id}' was not found.",
        )

    for row in rows:
        _require_row_access(request, row)

    return [
        MemoryResponse.from_row(row)
        for row in rows
    ]


@router.get(
    "/{memory_id}",
    response_model=MemoryResponse,
)
def read_memory(
    memory_id: str,
    request: Request,
    session: DatabaseSession,
    branch: MemoryBranch = MemoryBranch.ACTIVE,
) -> MemoryResponse:
    row = get_current_memory(
        session,
        memory_id=memory_id,
        branch=branch.value,
    )

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Memory '{memory_id}' was not found.",
        )

    _require_row_access(request, row)
    return MemoryResponse.from_row(row)


@router.put(
    "/{memory_id}",
    response_model=MemoryResponse,
    dependencies=[Depends(require_local_admin_writes)],
    summary="Local admin: replace memory without review",
)
def replace_memory(
    memory_id: str,
    request: MemoryUpdateRequest,
    http_request: Request,
    session: DatabaseSession,
) -> MemoryResponse:
    current = get_current_memory(
        session,
        memory_id=memory_id,
        branch=request.branch.value,
    )
    if current is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Memory '{memory_id}' was not found.",
        )
    require_action(http_request, "admin")
    _require_row_access(http_request, current)
    if request.metadata is not None:
        require_subject_access(http_request, request.metadata.subject)
    try:
        row = update_memory(
            session,
            memory_id=memory_id,
            content=request.content,
            memory_type=request.memory_type,
            source=request.source,
            branch=request.branch.value,
            metadata=request.metadata,
        )
    except MemoryNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    return MemoryResponse.from_row(row)


@router.delete(
    "/{memory_id}",
    response_model=MemoryResponse,
    dependencies=[Depends(require_local_admin_writes)],
    summary="Local admin: forget memory without review",
)
def remove_memory(
    memory_id: str,
    request: MemoryDeleteRequest,
    http_request: Request,
    session: DatabaseSession,
) -> MemoryResponse:
    current = get_current_memory(
        session,
        memory_id=memory_id,
        branch=request.branch.value,
    )
    if current is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Memory '{memory_id}' was not found.",
        )
    require_action(http_request, "admin")
    _require_row_access(http_request, current)
    try:
        row = delete_memory(
            session,
            memory_id=memory_id,
            source=request.source,
            branch=request.branch.value,
        )
    except MemoryNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    return MemoryResponse.from_row(row)
