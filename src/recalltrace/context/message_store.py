from collections.abc import Sequence
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from recalltrace.context.filter import is_protected_item
from recalltrace.context.session_store import get_conversation
from recalltrace.context.summary_history import (
    record_summary_version,
)
from recalltrace.context.tables import (
    ConversationMessageRow,
    ConversationSessionRow,
)
from recalltrace.context.working_memory import (
    InvalidWorkingMemoryError,
    VALID_ROLES,
    WorkingMemoryCapacityError,
    WorkingMemoryConflictError,
    WorkingMemoryItem,
    WorkingMemoryReplacement,
    WorkingMemoryUsage,
)


class ConversationNotFoundError(LookupError):
    """Raised when the requested conversation does not exist."""


def get_active_messages(
    session: Session,
    *,
    session_id: str,
) -> list[ConversationMessageRow]:
    """Load active messages in conversation order."""

    conversation = get_conversation(
        session,
        session_id,
    )

    if conversation is None:
        raise ConversationNotFoundError(
            "The requested conversation does not exist."
        )

    statement = (
        select(ConversationMessageRow)
        .where(
            ConversationMessageRow.session_id
            == conversation.session_id,
            ConversationMessageRow.is_archived.is_(False),
        )
        .order_by(
            ConversationMessageRow.is_summary.desc(),
            ConversationMessageRow.sequence_number.asc(),
        )
    )

    return list(session.scalars(statement).all())


def add_message(
    session: Session,
    *,
    session_id: str,
    role: str,
    content: str,
) -> ConversationMessageRow:
    """Save a message inside the caller's transaction."""

    clean_role = role.strip().lower()
    clean_content = content.strip()

    if clean_role not in VALID_ROLES:
        raise InvalidWorkingMemoryError(
            "The message role is invalid."
        )

    if not clean_content:
        raise InvalidWorkingMemoryError(
            "Message content cannot be empty."
        )

    conversation = get_conversation(
        session,
        session_id,
    )

    if conversation is None:
        raise ConversationNotFoundError(
            "The requested conversation does not exist."
        )

    active_messages = get_active_messages(
        session,
        session_id=conversation.session_id,
    )

    if len(active_messages) >= conversation.maximum_items:
        raise WorkingMemoryCapacityError(
            "Working memory item limit reached."
        )

    character_count = sum(
        len(message.content)
        for message in active_messages
    )

    if (
        character_count + len(clean_content)
        > conversation.maximum_characters
    ):
        raise WorkingMemoryCapacityError(
            "Working memory character limit reached."
        )

    # Archived messages are included so sequence numbers
    # are never reused.
    last_sequence = session.scalar(
        select(
            func.max(
                ConversationMessageRow.sequence_number
            )
        ).where(
            ConversationMessageRow.session_id
            == conversation.session_id
        )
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
            "The conversation changed. Reload it "
            "before retrying."
        )

    message = ConversationMessageRow(
        item_id=str(uuid4()),
        session_id=conversation.session_id,
        sequence_number=(last_sequence or 0) + 1,
        role=clean_role,
        content=clean_content,
        is_summary=False,
        is_archived=False,
        created_at=now,
    )

    session.add(message)
    session.flush()
    session.refresh(conversation)

    return message


def get_conversation_usage(
    session: Session,
    *,
    session_id: str,
) -> WorkingMemoryUsage:
    """Measure active working memory stored in the database."""

    conversation = get_conversation(
        session,
        session_id,
    )

    if conversation is None:
        raise ConversationNotFoundError(
            "The requested conversation does not exist."
        )

    messages = get_active_messages(
        session,
        session_id=conversation.session_id,
    )

    return WorkingMemoryUsage(
        item_count=len(messages),
        character_count=sum(
            len(message.content)
            for message in messages
        ),
        maximum_items=conversation.maximum_items,
        maximum_characters=conversation.maximum_characters,
    )


def load_working_memory(
    session: Session,
    *,
    session_id: str,
) -> tuple[WorkingMemoryItem, ...]:
    """Load database messages as working-memory items."""

    rows = get_active_messages(
        session,
        session_id=session_id,
    )

    return tuple(
        WorkingMemoryItem(
            item_id=row.item_id,
            session_id=row.session_id,
            role=row.role,
            content=row.content,
            created_at=row.created_at,
        )
        for row in rows
    )


def replace_active_prefix_with_summary(
    session: Session,
    *,
    session_id: str,
    content: str,
    summarized_item_ids: Sequence[str],
    recent_item_ids: Sequence[str],
    source: str = "automatic",
    model_name: str | None = "granite4.2:8b",
) -> WorkingMemoryReplacement:
    """Archive older messages and create one active summary."""

    clean_content = content.strip()

    if not clean_content:
        raise InvalidWorkingMemoryError(
            "Summary content cannot be empty."
        )

    if not summarized_item_ids:
        raise InvalidWorkingMemoryError(
            "summarized_item_ids cannot be empty."
        )

    conversation = get_conversation(
        session,
        session_id,
    )

    if conversation is None:
        raise ConversationNotFoundError(
            "The requested conversation does not exist."
        )

    active_messages = get_active_messages(
        session,
        session_id=conversation.session_id,
    )

    current_item_ids = tuple(
        message.item_id
        for message in active_messages
    )
    expected_item_ids = (
        tuple(summarized_item_ids)
        + tuple(recent_item_ids)
    )

    if current_item_ids != expected_item_ids:
        raise WorkingMemoryConflictError(
            "The conversation changed before the "
            "summary was saved."
        )

    summarized_messages = active_messages[
        :len(summarized_item_ids)
    ]
    recent_messages = active_messages[
        len(summarized_item_ids):
    ]

    final_character_count = (
        len(clean_content)
        + sum(
            len(message.content)
            for message in recent_messages
        )
    )

    if final_character_count > conversation.maximum_characters:
        raise WorkingMemoryCapacityError(
            "Rolling summary exceeds the character limit."
        )

    if len(recent_messages) + 1 > conversation.maximum_items:
        raise WorkingMemoryCapacityError(
            "Rolling summary exceeds the item limit."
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
            "The conversation changed while the "
            "summary was being saved."
        )

    for message in summarized_messages:
        message.is_archived = True

    last_sequence = session.scalar(
        select(
            func.max(
                ConversationMessageRow.sequence_number
            )
        ).where(
            ConversationMessageRow.session_id
            == conversation.session_id
        )
    )

    summary_row = ConversationMessageRow(
        item_id=str(uuid4()),
        session_id=conversation.session_id,
        sequence_number=(last_sequence or 0) + 1,
        role="tool",
        content=clean_content,
        is_summary=True,
        is_archived=False,
        created_at=now,
    )

    session.add(summary_row)
    session.flush()

    protected_item_ids = [
        message.item_id
        for message in summarized_messages
        if is_protected_item(
            WorkingMemoryItem(
                item_id=message.item_id,
                session_id=message.session_id,
                role=message.role,
                content=message.content,
                created_at=message.created_at,
            )
        )
    ]

    record_summary_version(
        session,
        session_id=conversation.session_id,
        summary_item_id=summary_row.item_id,
        archived_messages=summarized_messages,
        protected_item_ids=protected_item_ids,
        source=source,
        model_name=model_name,
    )

    session.refresh(conversation)

    summary_item = WorkingMemoryItem(
        item_id=summary_row.item_id,
        session_id=summary_row.session_id,
        role=summary_row.role,
        content=summary_row.content,
        created_at=summary_row.created_at,
    )

    return WorkingMemoryReplacement(
        summary_item=summary_item,
        removed_item_count=len(
            summarized_item_ids
        ),
    )