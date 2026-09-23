from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import update
from sqlalchemy.orm import Session

from recalltrace.context.message_store import (
    get_active_messages,
)
from recalltrace.context.session_store import (
    get_conversation,
)
from recalltrace.context.summary_history import (
    get_archived_messages_for_summary,
    get_summary_version,
)
from recalltrace.context.tables import (
    ConversationSessionRow,
)
from recalltrace.context.working_memory import (
    WorkingMemoryCapacityError,
    WorkingMemoryConflictError,
)


class SummaryAlreadyRolledBackError(RuntimeError):
    """Raised when a summary was already rolled back."""


class SummaryRollbackConflictError(RuntimeError):
    """Raised when the requested summary is not active."""


@dataclass(frozen=True, slots=True)
class SummaryRollbackResult:
    """Result of restoring messages from one summary."""

    session_id: str
    version: int
    restored_item_count: int
    archived_summary_item_id: str


def rollback_summary_version(
    session: Session,
    *,
    session_id: str,
    version: int,
) -> SummaryRollbackResult:
    """Restore the original messages used by a summary."""

    conversation = get_conversation(
        session,
        session_id,
    )

    if conversation is None:
        raise SummaryRollbackConflictError(
            "The requested conversation does not exist."
        )

    history = get_summary_version(
        session,
        session_id=session_id,
        version=version,
    )

    if history.is_rolled_back:
        raise SummaryAlreadyRolledBackError(
            "This summary version was already rolled back."
        )

    active_messages = get_active_messages(
        session,
        session_id=session_id,
    )

    active_summary = next(
        (
            message
            for message in active_messages
            if (
                message.is_summary
                and message.item_id
                == history.summary_item_id
            )
        ),
        None,
    )

    if active_summary is None:
        raise SummaryRollbackConflictError(
            "Only the current active summary can be rolled back."
        )

    archived_messages = (
        get_archived_messages_for_summary(
            session,
            session_id=session_id,
            version=version,
        )
    )

    if any(
        not message.is_archived
        for message in archived_messages
    ):
        raise SummaryRollbackConflictError(
            "Some original messages are already active."
        )

    remaining_active_messages = [
        message
        for message in active_messages
        if message.item_id != active_summary.item_id
    ]

    final_item_count = (
        len(remaining_active_messages)
        + len(archived_messages)
    )

    final_character_count = sum(
        len(message.content)
        for message in remaining_active_messages
    ) + sum(
        len(message.content)
        for message in archived_messages
    )

    if final_item_count > conversation.maximum_items:
        raise WorkingMemoryCapacityError(
            "Rollback would exceed the item limit."
        )

    if (
        final_character_count
        > conversation.maximum_characters
    ):
        raise WorkingMemoryCapacityError(
            "Rollback would exceed the character limit."
        )

    expected_revision = conversation.revision
    now = datetime.now(timezone.utc)

    revision_update = session.execute(
        update(ConversationSessionRow)
        .where(
            ConversationSessionRow.session_id
            == conversation.session_id,
            ConversationSessionRow.revision
            == expected_revision,
        )
        .values(
            revision=expected_revision + 1,
            updated_at=now,
        )
        .execution_options(synchronize_session=False)
    )

    if revision_update.rowcount != 1:
        raise WorkingMemoryConflictError(
            "The conversation changed before rollback."
        )

    active_summary.is_archived = True

    for message in archived_messages:
        message.is_archived = False

    history.is_rolled_back = True
    history.rolled_back_at = now

    session.flush()
    session.refresh(conversation)

    return SummaryRollbackResult(
        session_id=session_id,
        version=version,
        restored_item_count=len(archived_messages),
        archived_summary_item_id=active_summary.item_id,
    )