import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from recalltrace.context.message_store import (
    add_message,
    get_active_messages,
    replace_active_prefix_with_summary,
)
from recalltrace.context.session_store import (
    create_conversation,
)
from recalltrace.context.summary_rollback import (
    SummaryAlreadyRolledBackError,
    rollback_summary_version,
)
from recalltrace.context.tables import (
    ConversationMessageRow,
    SummaryVersionRow,
)
from recalltrace.database import Base


@pytest.fixture
def database_session(tmp_path):
    database_path = tmp_path / "summary-rollback.db"
    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}"
    )
    Base.metadata.create_all(engine)

    try:
        with Session(engine) as session:
            yield session
    finally:
        engine.dispose()


def create_summarized_conversation(
    database_session,
) -> tuple[str, list[str], list[str]]:
    """Create a conversation containing one active summary."""

    create_conversation(
        database_session,
        session_id="chat-101",
    )

    old_messages = [
        add_message(
            database_session,
            session_id="chat-101",
            role="user",
            content="First older message.",
        ),
        add_message(
            database_session,
            session_id="chat-101",
            role="assistant",
            content="Second older message.",
        ),
    ]

    recent_messages = [
        add_message(
            database_session,
            session_id="chat-101",
            role="user",
            content="First recent message.",
        ),
        add_message(
            database_session,
            session_id="chat-101",
            role="assistant",
            content="Second recent message.",
        ),
    ]

    replacement = replace_active_prefix_with_summary(
        database_session,
        session_id="chat-101",
        content="Summary of the older messages.",
        summarized_item_ids=[
            message.item_id
            for message in old_messages
        ],
        recent_item_ids=[
            message.item_id
            for message in recent_messages
        ],
        source="automatic",
        model_name="granite4.2:8b",
    )

    return (
        replacement.summary_item.item_id,
        [
            message.item_id
            for message in old_messages
        ],
        [
            message.item_id
            for message in recent_messages
        ],
    )


def test_rollback_restores_original_messages(
    database_session,
) -> None:
    with database_session.begin():
        (
            summary_item_id,
            old_item_ids,
            recent_item_ids,
        ) = create_summarized_conversation(
            database_session
        )

    with database_session.begin():
        result = rollback_summary_version(
            database_session,
            session_id="chat-101",
            version=1,
        )

    assert result.restored_item_count == 2
    assert (
        result.archived_summary_item_id
        == summary_item_id
    )

    active_messages = get_active_messages(
        database_session,
        session_id="chat-101",
    )

    assert [
        message.item_id
        for message in active_messages
    ] == old_item_ids + recent_item_ids

    saved_summary = database_session.scalar(
        select(ConversationMessageRow).where(
            ConversationMessageRow.item_id
            == summary_item_id
        )
    )

    assert saved_summary is not None
    assert saved_summary.is_archived is True

    history = database_session.scalar(
        select(SummaryVersionRow).where(
            SummaryVersionRow.session_id
            == "chat-101",
            SummaryVersionRow.version == 1,
        )
    )

    assert history is not None
    assert history.is_rolled_back is True
    assert history.rolled_back_at is not None


def test_cannot_rollback_same_summary_twice(
    database_session,
) -> None:
    with database_session.begin():
        create_summarized_conversation(
            database_session
        )

    with database_session.begin():
        rollback_summary_version(
            database_session,
            session_id="chat-101",
            version=1,
        )

    with pytest.raises(SummaryAlreadyRolledBackError):
        rollback_summary_version(
            database_session,
            session_id="chat-101",
            version=1,
        )