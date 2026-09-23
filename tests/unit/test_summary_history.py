import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from recalltrace.context.message_store import add_message
from recalltrace.context.session_store import (
    create_conversation,
)
from recalltrace.context.summary_history import (
    SummaryHistoryError,
    SummaryVersionNotFoundError,
    get_archived_messages_for_summary,
    get_summary_version,
    list_summary_versions,
    record_summary_version,
)
from recalltrace.context.tables import ConversationMessageRow
from recalltrace.database import Base


@pytest.fixture
def database_session(tmp_path):
    database_path = tmp_path / "summary-history.db"
    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}"
    )
    Base.metadata.create_all(engine)

    try:
        with Session(engine) as session:
            yield session
    finally:
        engine.dispose()


def add_summary_row(
    database_session,
    *,
    item_id: str,
    session_id: str,
    sequence_number: int,
    content: str,
):
    summary = ConversationMessageRow(
        item_id=item_id,
        session_id=session_id,
        sequence_number=sequence_number,
        role="tool",
        content=content,
        is_summary=True,
        is_archived=False,
    )
    database_session.add(summary)
    database_session.flush()
    return summary


def test_records_summary_creation_details(
    database_session,
) -> None:
    with database_session.begin():
        create_conversation(
            database_session,
            session_id="chat-101",
        )

        first = add_message(
            database_session,
            session_id="chat-101",
            role="user",
            content="Returns are allowed within 30 days.",
        )
        second = add_message(
            database_session,
            session_id="chat-101",
            role="user",
            content="The customer said hello.",
        )

        first.is_archived = True
        second.is_archived = True

        summary = add_summary_row(
            database_session,
            item_id="summary-101",
            session_id="chat-101",
            sequence_number=3,
            content="Return discussion summary.",
        )

        history = record_summary_version(
            database_session,
            session_id="chat-101",
            summary_item_id=summary.item_id,
            archived_messages=[first, second],
            protected_item_ids=[first.item_id],
            source="automatic",
            model_name="granite4.2:8b",
        )

    assert history.version == 1
    assert history.archived_item_ids == [
        first.item_id,
        second.item_id,
    ]
    assert history.protected_item_ids == [
        first.item_id
    ]
    assert history.original_item_count == 2
    assert history.model_name == "granite4.2:8b"


def test_second_summary_links_to_previous_summary(
    database_session,
) -> None:
    with database_session.begin():
        create_conversation(
            database_session,
            session_id="chat-101",
        )

        first = add_message(
            database_session,
            session_id="chat-101",
            role="user",
            content="Original conversation.",
        )
        first.is_archived = True

        first_summary = add_summary_row(
            database_session,
            item_id="summary-101",
            session_id="chat-101",
            sequence_number=2,
            content="First summary.",
        )

        record_summary_version(
            database_session,
            session_id="chat-101",
            summary_item_id=first_summary.item_id,
            archived_messages=[first],
            protected_item_ids=[],
            source="automatic",
            model_name="granite4.2:8b",
        )

        newer_message = add_message(
            database_session,
            session_id="chat-101",
            role="user",
            content="New conversation detail.",
        )

        first_summary.is_archived = True
        newer_message.is_archived = True

        second_summary = add_summary_row(
            database_session,
            item_id="summary-102",
            session_id="chat-101",
            sequence_number=4,
            content="Updated summary.",
        )

        record_summary_version(
            database_session,
            session_id="chat-101",
            summary_item_id=second_summary.item_id,
            archived_messages=[
                first_summary,
                newer_message,
            ],
            protected_item_ids=[],
            source="automatic",
            model_name="granite4.2:8b",
        )

    history = list_summary_versions(
        database_session,
        session_id="chat-101",
    )

    assert [item.version for item in history] == [1, 2]
    assert history[1].previous_summary_item_id == (
        first_summary.item_id
    )


def test_loads_summary_version_and_original_messages(
    database_session,
) -> None:
    with database_session.begin():
        create_conversation(
            database_session,
            session_id="chat-101",
        )

        first = add_message(
            database_session,
            session_id="chat-101",
            role="user",
            content="The order arrived damaged.",
        )
        second = add_message(
            database_session,
            session_id="chat-101",
            role="assistant",
            content="The return policy was checked.",
        )

        first.is_archived = True
        second.is_archived = True

        summary = add_summary_row(
            database_session,
            item_id="summary-101",
            session_id="chat-101",
            sequence_number=3,
            content="The customer reported a damaged order.",
        )

        record_summary_version(
            database_session,
            session_id="chat-101",
            summary_item_id=summary.item_id,
            archived_messages=[first, second],
            protected_item_ids=[],
            source="automatic",
            model_name="granite4.2:8b",
        )

    saved_version = get_summary_version(
        database_session,
        session_id="chat-101",
        version=1,
    )

    archived_messages = (
        get_archived_messages_for_summary(
            database_session,
            session_id="chat-101",
            version=1,
        )
    )

    assert saved_version.summary_item_id == "summary-101"
    assert len(archived_messages) == 2
    assert archived_messages[0].content == (
        "The order arrived damaged."
    )
    assert archived_messages[1].content == (
        "The return policy was checked."
    )


def test_missing_summary_version_is_rejected(
    database_session,
) -> None:
    with database_session.begin():
        create_conversation(
            database_session,
            session_id="chat-101",
        )

    with pytest.raises(SummaryVersionNotFoundError):
        get_summary_version(
            database_session,
            session_id="chat-101",
            version=99,
        )


def test_rejects_protected_item_outside_summary_input(
    database_session,
) -> None:
    with pytest.raises(SummaryHistoryError):
        with database_session.begin():
            create_conversation(
                database_session,
                session_id="chat-101",
            )

            message = add_message(
                database_session,
                session_id="chat-101",
                role="user",
                content="Original message.",
            )
            message.is_archived = True

            summary = add_summary_row(
                database_session,
                item_id="summary-101",
                session_id="chat-101",
                sequence_number=2,
                content="Summary.",
            )

            record_summary_version(
                database_session,
                session_id="chat-101",
                summary_item_id=summary.item_id,
                archived_messages=[message],
                protected_item_ids=[
                    "unknown-message"
                ],
                source="automatic",
                model_name="granite4.2:8b",
            )