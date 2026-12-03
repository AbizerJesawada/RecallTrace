from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status

from recalltrace.context.compaction import (
    StaleSummaryProposalError,
    SummaryNotUsefulError,
    UnsafeSummaryProposalError,
    apply_summary_proposal,
)
from recalltrace.context.filter import filter_context
from recalltrace.context.ollama_summary import (
    OllamaSummaryGenerationError,
    OllamaSummaryGenerator,
)
from recalltrace.context.persistent_working_memory import (
    PersistentWorkingMemoryStore,
)
from recalltrace.context.rolling_summary import (
    RollingSummaryNotUsefulError,
    RollingSummaryPolicy,
    apply_rolling_summary_if_needed,
)
from recalltrace.context.schemas import (
    ContextCompactionRequest,
    ContextCompactionResponse,
    SummaryArchivedMessagesResponse,
    SummaryHistoryResponse,
    SummaryRollbackResponse,
    SummaryVersionResponse,
    WorkingMemoryAddRequest,
    WorkingMemoryClearResponse,
    WorkingMemoryContextResponse,
    WorkingMemoryItemResponse,
    WorkingMemoryUsageResponse,
)
from recalltrace.context.summary import create_extractive_summary
from recalltrace.context.summary_history import (
    SummaryConversationNotFoundError,
    SummaryHistoryError,
    SummaryVersionNotFoundError,
    get_archived_messages_for_summary,
    list_summary_versions,
)
from recalltrace.context.summary_rollback import (
    SummaryAlreadyRolledBackError,
    SummaryRollbackConflictError,
)
from recalltrace.context.working_memory import (
    InvalidWorkingMemoryError,
    WorkingMemoryCapacityError,
    WorkingMemoryConflictError,
)
from recalltrace.database import SessionLocal
from recalltrace.reliability.security import require_action


router = APIRouter(
    prefix="/working-memory",
    tags=["working-memory"],
)


persistent_working_memory_store = (
    PersistentWorkingMemoryStore(
        session_factory=SessionLocal,
    )
)


def get_working_memory_store() -> PersistentWorkingMemoryStore:
    return persistent_working_memory_store


def get_rolling_summary_generator() -> OllamaSummaryGenerator:
    return OllamaSummaryGenerator()


WorkingMemoryStoreDependency = Annotated[
    PersistentWorkingMemoryStore,
    Depends(get_working_memory_store),
]

RollingSummaryGeneratorDependency = Annotated[
    OllamaSummaryGenerator,
    Depends(get_rolling_summary_generator),
]


@router.post(
    "/{session_id}/items",
    response_model=WorkingMemoryItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_working_memory_item(
    session_id: str,
    request: WorkingMemoryAddRequest,
    http_request: Request,
    store: WorkingMemoryStoreDependency,
    summary_generator: RollingSummaryGeneratorDependency,
) -> WorkingMemoryItemResponse:
    require_action(http_request, "write")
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

    try:
        apply_rolling_summary_if_needed(
            store=store,
            session_id=session_id,
            policy=RollingSummaryPolicy(),
            summary_generator=summary_generator,
        )
    except (
        OllamaSummaryGenerationError,
        RollingSummaryNotUsefulError,
        WorkingMemoryConflictError,
        WorkingMemoryCapacityError,
    ):
        # The new message remains stored even if automatic
        # summarization is unavailable or rejected.
        pass

    return WorkingMemoryItemResponse.model_validate(item)


@router.get(
    "/{session_id}/summaries",
    response_model=SummaryHistoryResponse,
)
def read_summary_history(
    session_id: str,
    store: WorkingMemoryStoreDependency,
) -> SummaryHistoryResponse:
    """Return all summary versions for one conversation."""

    try:
        with store.session_factory() as database_session:
            history = list_summary_versions(
                database_session,
                session_id=session_id,
            )

            summaries = [
                SummaryVersionResponse.model_validate(item)
                for item in history
            ]

    except SummaryConversationNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    return SummaryHistoryResponse(
        session_id=session_id,
        summaries=summaries,
    )


@router.get(
    "/{session_id}/summaries/{version}/messages",
    response_model=SummaryArchivedMessagesResponse,
)
def read_summary_archived_messages(
    session_id: str,
    version: int,
    store: WorkingMemoryStoreDependency,
) -> SummaryArchivedMessagesResponse:
    """Return the original messages used by a summary."""

    try:
        with store.session_factory() as database_session:
            messages = get_archived_messages_for_summary(
                database_session,
                session_id=session_id,
                version=version,
            )

            message_responses = [
                WorkingMemoryItemResponse.model_validate(
                    message
                )
                for message in messages
            ]

    except SummaryVersionNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except SummaryHistoryError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error

    return SummaryArchivedMessagesResponse(
        session_id=session_id,
        version=version,
        messages=message_responses,
    )


@router.post(
    "/{session_id}/summaries/{version}/rollback",
    response_model=SummaryRollbackResponse,
)
def rollback_working_memory_summary(
    session_id: str,
    version: int,
    http_request: Request,
    store: WorkingMemoryStoreDependency,
) -> SummaryRollbackResponse:
    """Restore the original messages from a summary."""

    require_action(http_request, "write")
    try:
        result = store.rollback_summary(
            session_id=session_id,
            version=version,
        )

    except SummaryVersionNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except SummaryHistoryError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    except (
        SummaryAlreadyRolledBackError,
        SummaryRollbackConflictError,
        WorkingMemoryConflictError,
        WorkingMemoryCapacityError,
    ) as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    return SummaryRollbackResponse(
        session_id=result.session_id,
        version=result.version,
        restored_item_count=(
            result.restored_item_count
        ),
        archived_summary_item_id=(
            result.archived_summary_item_id
        ),
    )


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
        usage=WorkingMemoryUsageResponse.model_validate(
            usage
        ),
    )


@router.delete(
    "/{session_id}",
    response_model=WorkingMemoryClearResponse,
)
def clear_working_memory(
    session_id: str,
    http_request: Request,
    store: WorkingMemoryStoreDependency,
) -> WorkingMemoryClearResponse:
    require_action(http_request, "write")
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


@router.post(
    "/{session_id}/compact",
    response_model=ContextCompactionResponse,
)
def compact_working_memory(
    session_id: str,
    request: ContextCompactionRequest,
    http_request: Request,
    store: WorkingMemoryStoreDependency,
) -> ContextCompactionResponse:
    require_action(http_request, "write")
    try:
        context = store.get_context(session_id)
    except InvalidWorkingMemoryError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error

    filtered = filter_context(
        context,
        recent_item_count=request.recent_item_count,
    )
    proposal = create_extractive_summary(filtered)

    applied = False
    removed_item_count = 0

    if request.apply:
        try:
            result = apply_summary_proposal(
                store=store,
                session_id=session_id,
                proposal=proposal,
            )
        except UnsafeSummaryProposalError as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(error),
            ) from error
        except (
            StaleSummaryProposalError,
            SummaryNotUsefulError,
            WorkingMemoryCapacityError,
        ) as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(error),
            ) from error

        applied = True
        removed_item_count = result.removed_item_count

    return ContextCompactionResponse(
        session_id=session_id,
        applied=applied,
        is_safe=proposal.validation.is_safe,
        summary_text=proposal.summary_text,
        included_item_ids=list(
            proposal.included_item_ids
        ),
        excluded_item_ids=list(
            proposal.excluded_item_ids
        ),
        protected_item_ids=list(
            proposal.protected_item_ids
        ),
        missing_protected_item_ids=list(
            proposal.validation.missing_protected_item_ids
        ),
        original_item_count=(
            filtered.original_item_count
        ),
        selected_item_count=(
            filtered.selected_item_count
        ),
        original_character_count=(
            proposal.original_character_count
        ),
        summary_character_count=(
            proposal.summary_character_count
        ),
        removed_item_count=removed_item_count,
    )