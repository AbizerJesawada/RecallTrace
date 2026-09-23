import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from recalltrace.context.session_store import (
    ConversationAlreadyExistsError,
    InvalidConversationError,
    create_conversation,
    get_conversation,
)
from recalltrace.database import Base


@pytest.fixture
def database_session(tmp_path):
    database_path = tmp_path / "sessions-test.db"
    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}"
    )

    Base.metadata.create_all(engine)

    try:
        with Session(engine) as session:
            yield session
    finally:
        engine.dispose()


def test_creates_and_finds_conversation(
    database_session,
) -> None:
    create_conversation(
        database_session,
        session_id="chat-101",
    )
    database_session.commit()

    # Clear cached objects so the next lookup reads the database.
    database_session.expunge_all()

    conversation = get_conversation(
        database_session,
        "chat-101",
    )

    assert conversation is not None
    assert conversation.session_id == "chat-101"
    assert conversation.maximum_items == 20
    assert conversation.maximum_characters == 8_000
    assert conversation.revision == 0


def test_missing_conversation_returns_none(
    database_session,
) -> None:
    conversation = get_conversation(
        database_session,
        "unknown-chat",
    )

    assert conversation is None


def test_duplicate_conversation_is_rejected(
    database_session,
) -> None:
    create_conversation(
        database_session,
        session_id="chat-101",
    )

    with pytest.raises(ConversationAlreadyExistsError):
        create_conversation(
            database_session,
            session_id="chat-101",
        )


def test_empty_conversation_id_is_rejected(
    database_session,
) -> None:
    with pytest.raises(InvalidConversationError):
        create_conversation(
            database_session,
            session_id="   ",
        )


def test_rollback_removes_uncommitted_conversation(
    database_session,
) -> None:
    create_conversation(
        database_session,
        session_id="chat-101",
    )

    database_session.rollback()

    assert get_conversation(
        database_session,
        "chat-101",
    ) is None