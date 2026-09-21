from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from recalltrace.working_memory import (
    InvalidWorkingMemoryError,
    WorkingMemoryCapacityError,
    WorkingMemoryStore,
    working_memory_store,
)
from recalltrace.working_memory_schemas import (
    WorkingMemoryAddRequest,
    WorkingMemoryClearResponse,
    WorkingMemoryContextResponse,
    WorkingMemoryItemResponse,
    WorkingMemoryUsageResponse,
)


router = APIRouter(
    prefix="/working-memory",
    tags=["working-memory"],
)


def get_working_memory_store() -> WorkingMemoryStore:
    return working_memory_store


WorkingMemoryStoreDependency = Annotated[
    WorkingMemoryStore,
    Depends(get_working_memory_store),
]


@router.post(
    "/{session_id}/items",
    response_model=WorkingMemoryItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_working_memory_item(
    session_id: str,
    request: WorkingMemoryAddRequest,
    store: WorkingMemoryStoreDependency,
) -> WorkingMemoryItemResponse:
    try:
        item = store.add_item(
            session_id=session_id,
            role=request.role.value,
            content=request.content,
        )
    except InvalidWorkingMemoryError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    except WorkingMemoryCapacityError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    return WorkingMemoryItemResponse.model_validate(item)


@router.get(
    "/{session_id}",
    response_model=WorkingMemoryContextResponse,
)
def read_working_memory(
    session_id: str,
    store: WorkingMemoryStoreDependency,
) -> WorkingMemoryContextResponse:
    try:
        items = store.get_context(session_id)
        usage = store.get_usage(session_id)
    except InvalidWorkingMemoryError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error

    return WorkingMemoryContextResponse(
        session_id=session_id,
        items=[
            WorkingMemoryItemResponse.model_validate(item)
            for item in items
        ],
        usage=WorkingMemoryUsageResponse.model_validate(usage),
    )


@router.delete(
    "/{session_id}",
    response_model=WorkingMemoryClearResponse,
)
def clear_working_memory(
    session_id: str,
    store: WorkingMemoryStoreDependency,
) -> WorkingMemoryClearResponse:
    try:
        removed_count = store.clear_session(session_id)
    except InvalidWorkingMemoryError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error

    return WorkingMemoryClearResponse(
        session_id=session_id,
        removed_item_count=removed_count,
    )