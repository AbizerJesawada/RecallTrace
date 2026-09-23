import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from recalltrace.context.message_store import (
    ConversationNotFoundError,
    add_message,
    get_active_messages,
    get_conversation_usage,
    load_working_memory,
)
from recalltrace.context.session_store import (
    create_conversation,
    get_conversation,
)
from recalltrace.context.working_memory import (
    WorkingMemoryCapacityError,
)
from recalltrace.context.tables import ConversationMessageRow
from recalltrace.database import Base


@pytest.fixture
def database_session(tmp_path):
    database_path = tmp_path / "messages-test.db"
    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}"
    )

    Base.metadata.create_all(engine)

    try:
        with Session(engine) as session:
            yield session
    finally:
        engine.dispose()


def test_loads_only_active_messages_for_requested_chat(
    database_session,
) -> None:
    create_conversation(
        database_session,
        session_id="chat-101",
    )
    create_conversation(
        database_session,
        session_id="chat-102",
    )

    database_session.add_all([
        ConversationMessageRow(
            item_id="old-message",
            session_id="chat-101",
            sequence_number=1,
            role="user",
            content="An older archived message.",
            is_archived=True,
        ),
        ConversationMessageRow(
            item_id="recent-message",
            session_id="chat-101",
            sequence_number=3,
            role="user",
            content="What happens next?",
        ),
        ConversationMessageRow(
            item_id="summary",
            session_id="chat-101",
            sequence_number=2,
            role="tool",
            content="Summary of the earlier conversation.",
            is_summary=True,
        ),
        ConversationMessageRow(
            item_id="other-chat-message",
            session_id="chat-102",
            sequence_number=1,
            role="user",
            content="A message from another chat.",
        ),
    ])
    database_session.commit()

    messages = get_active_messages(
        database_session,
        session_id="chat-101",
    )

    assert [message.item_id for message in messages] == [
        "summary",
        "recent-message",
    ]


def test_existing_chat_without_messages_returns_empty_list(
    database_session,
) -> None:
    create_conversation(
        database_session,
        session_id="chat-101",
    )
    database_session.commit()

    messages = get_active_messages(
        database_session,
        session_id="chat-101",
    )

    assert messages == []


def test_missing_chat_raises_clear_error(
    database_session,
) -> None:
    with pytest.raises(ConversationNotFoundError):
        get_active_messages(
            database_session,
            session_id="unknown-chat",
        )

def test_add_message_saves_in_order(
    database_session,
) -> None:
    with database_session.begin():
        create_conversation(
            database_session,
            session_id="chat-101",
        )

        add_message(
            database_session,
            session_id="chat-101",
            role="user",
            content="Hello",
        )
        add_message(
            database_session,
            session_id="chat-101",
            role="assistant",
            content="How can I help?",
        )

    database_session.expunge_all()

    messages = get_active_messages(
        database_session,
        session_id="chat-101",
    )
    conversation = get_conversation(
        database_session,
        "chat-101",
    )

    assert [message.content for message in messages] == [
        "Hello",
        "How can I help?",
    ]
    assert [message.sequence_number for message in messages] == [
        1,
        2,
    ]
    assert conversation.revision == 2


def test_uncommitted_message_is_rolled_back(
    database_session,
) -> None:
    # Save the conversation first.
    with database_session.begin():
        create_conversation(
            database_session,
            session_id="chat-101",
        )

    # Simulate a failure before the message transaction commits.
    with pytest.raises(RuntimeError, match="Simulated failure"):
        with database_session.begin():
            add_message(
                database_session,
                session_id="chat-101",
                role="user",
                content="Can I return my shoes?",
            )
            raise RuntimeError("Simulated failure")

    database_session.expunge_all()

    messages = get_active_messages(
        database_session,
        session_id="chat-101",
    )
    conversation = get_conversation(
        database_session,
        "chat-101",
    )

    assert messages == []
    assert conversation is not None
    assert conversation.revision == 0


def test_full_conversation_rejects_new_message(
    database_session,
) -> None:
    with database_session.begin():
        create_conversation(
            database_session,
            session_id="chat-101",
            maximum_items=1,
        )
        add_message(
            database_session,
            session_id="chat-101",
            role="user",
            content="First message",
        )

    with pytest.raises(WorkingMemoryCapacityError):
        with database_session.begin():
            add_message(
                database_session,
                session_id="chat-101",
                role="user",
                content="Second message",
            )

    database_session.expunge_all()

    messages = get_active_messages(
        database_session,
        session_id="chat-101",
    )
    conversation = get_conversation(
        database_session,
        "chat-101",
    )

    assert len(messages) == 1
    assert messages[0].content == "First message"
    assert conversation.revision == 1

def test_character_limit_rejects_message_before_item_limit(
    database_session,
) -> None:
    with database_session.begin():
        create_conversation(
            database_session,
            session_id="chat-101",
            maximum_items=20,
            maximum_characters=10,
        )

        add_message(
            database_session,
            session_id="chat-101",
            role="user",
            content="Hello",  # 5 characters
        )

    with pytest.raises(WorkingMemoryCapacityError):
        with database_session.begin():
            add_message(
                database_session,
                session_id="chat-101",
                role="user",
                content="World!",  # 6 more would total 11
            )

    database_session.expunge_all()

    messages = get_active_messages(
        database_session,
        session_id="chat-101",
    )
    conversation = get_conversation(
        database_session,
        "chat-101",
    )

    assert len(messages) == 1
    assert messages[0].content == "Hello"
    assert conversation is not None
    assert conversation.revision == 1

def test_usage_counts_only_active_messages(
    database_session,
) -> None:
    with database_session.begin():
        create_conversation(
            database_session,
            session_id="chat-101",
            maximum_items=20,
            maximum_characters=100,
        )

        old_message = add_message(
            database_session,
            session_id="chat-101",
            role="user",
            content="Old message",
        )
        add_message(
            database_session,
            session_id="chat-101",
            role="user",
            content="Hello",
        )
        add_message(
            database_session,
            session_id="chat-101",
            role="assistant",
            content="Welcome",
        )

        old_message.is_archived = True

    usage = get_conversation_usage(
        database_session,
        session_id="chat-101",
    )

    assert usage.item_count == 2
    assert usage.character_count == 12
    assert usage.maximum_items == 20
    assert usage.maximum_characters == 100


def test_loads_database_messages_as_working_memory(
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
            content="Can I return my shoes?",
        )
        second = add_message(
            database_session,
            session_id="chat-101",
            role="assistant",
            content="I will check the return policy.",
        )

        first_id = first.item_id
        second_id = second.item_id

    database_session.expunge_all()

    items = load_working_memory(
        database_session,
        session_id="chat-101",
    )

    assert len(items) == 2

    assert items[0].item_id == first_id
    assert items[0].role == "user"
    assert items[0].content == "Can I return my shoes?"

    assert items[1].item_id == second_id
    assert items[1].role == "assistant"
    assert items[1].content == (
        "I will check the return policy."
    )