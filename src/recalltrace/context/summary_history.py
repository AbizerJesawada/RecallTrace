from collections.abc import Sequence
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from recalltrace.context.session_store import get_conversation
from recalltrace.context.tables import (
    ConversationMessageRow,
    SummaryVersionRow,
)


VALID_SUMMARY_SOURCES = {
    "automatic",
    "manual",
}


class SummaryHistoryError(ValueError):
    """Raised when summary-history information is invalid."""


class SummaryConversationNotFoundError(LookupError):
    """Raised when a summary's conversation does not exist."""

class SummaryVersionNotFoundError(LookupError):
    """Raised when a summary version does not exist."""

def record_summary_version(
    session: Session,
    *,
    session_id: str,
    summary_item_id: str,
    archived_messages: Sequence[ConversationMessageRow],
    protected_item_ids: Sequence[str],
    source: str,
    model_name: str | None,
) -> SummaryVersionRow:
    """Record how one summary was created."""

    conversation = get_conversation(
        session,
        session_id,
    )

    if conversation is None:
        raise SummaryConversationNotFoundError(
            "The requested conversation does not exist."
        )

    clean_source = source.strip().lower()

    if clean_source not in VALID_SUMMARY_SOURCES:
        raise SummaryHistoryError(
            "Summary source must be automatic or manual."
        )

    if not archived_messages:
        raise SummaryHistoryError(
            "A summary must reference at least one message."
        )

    summary_message = session.get(
        ConversationMessageRow,
        summary_item_id,
    )

    if (
        summary_message is None
        or summary_message.session_id != session_id
        or not summary_message.is_summary
    ):
        raise SummaryHistoryError(
            "The summary message is invalid."
        )

    archived_item_ids = [
        message.item_id
        for message in archived_messages
    ]
    archived_id_set = set(archived_item_ids)

    if not set(protected_item_ids).issubset(
        archived_id_set
    ):
        raise SummaryHistoryError(
            "Protected items must belong to the summary input."
        )

    latest_version = session.scalar(
        select(func.max(SummaryVersionRow.version)).where(
            SummaryVersionRow.session_id == session_id
        )
    )

    previous_summary_item_id = next(
        (
            message.item_id
            for message in archived_messages
            if message.is_summary
        ),
        None,
    )

    history_row = SummaryVersionRow(
        summary_version_id=str(uuid4()),
        session_id=session_id,
        version=(latest_version or 0) + 1,
        summary_item_id=summary_item_id,
        previous_summary_item_id=(
            previous_summary_item_id
        ),
        archived_item_ids=archived_item_ids,
        protected_item_ids=list(protected_item_ids),
        source=clean_source,
        model_name=(
            model_name.strip()
            if model_name and model_name.strip()
            else None
        ),
        original_item_count=len(archived_messages),
        original_character_count=sum(
            len(message.content)
            for message in archived_messages
        ),
        summary_character_count=len(
            summary_message.content
        ),
        is_rolled_back=False,
    )

    session.add(history_row)
    session.flush()

    return history_row


def list_summary_versions(
    session: Session,
    *,
    session_id: str,
) -> list[SummaryVersionRow]:
    """Return summary history from oldest to newest."""

    conversation = get_conversation(
        session,
        session_id,
    )

    if conversation is None:
        raise SummaryConversationNotFoundError(
            "The requested conversation does not exist."
        )

    statement = (
        select(SummaryVersionRow)
        .where(
            SummaryVersionRow.session_id == session_id
        )
        .order_by(SummaryVersionRow.version.asc())
    )

    return list(session.scalars(statement).all())

def get_summary_version(
    session: Session,
    *,
    session_id: str,
    version: int,
) -> SummaryVersionRow:
    """Return one saved summary version."""

    if version < 1:
        raise SummaryHistoryError(
            "Summary version must be at least 1."
        )

    statement = select(SummaryVersionRow).where(
        SummaryVersionRow.session_id == session_id,
        SummaryVersionRow.version == version,
    )

    history = session.scalar(statement)

    if history is None:
        raise SummaryVersionNotFoundError(
            f"Summary version {version} was not found."
        )

    return history


def get_archived_messages_for_summary(
    session: Session,
    *,
    session_id: str,
    version: int,
) -> list[ConversationMessageRow]:
    """Return the original messages used by a summary."""

    history = get_summary_version(
        session,
        session_id=session_id,
        version=version,
    )

    archived_item_ids = history.archived_item_ids

    if not archived_item_ids:
        return []

    statement = (
        select(ConversationMessageRow)
        .where(
            ConversationMessageRow.session_id
            == session_id,
            ConversationMessageRow.item_id.in_(
                archived_item_ids
            ),
        )
        .order_by(
            ConversationMessageRow.sequence_number.asc()
        )
    )

    messages = list(session.scalars(statement).all())

    if len(messages) != len(archived_item_ids):
        raise SummaryHistoryError(
            "Some archived summary messages are missing."
        )

    return messages