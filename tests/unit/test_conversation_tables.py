from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session

from recalltrace.context.tables import (
    ConversationMessageRow,
    ConversationSessionRow,
)
from recalltrace.database import Base


def test_conversation_tables_are_created(tmp_path) -> None:
    database_path = tmp_path / "test.db"
    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}"
    )

    try:
        Base.metadata.create_all(engine)

        table_names = inspect(engine).get_table_names()

        assert "conversation_sessions" in table_names
        assert "conversation_messages" in table_names
        assert "summary_versions" in table_names
    finally:
        engine.dispose()


def test_saved_message_survives_reconnection(tmp_path) -> None:
    database_path = tmp_path / "test.db"
    database_url = f"sqlite:///{database_path.as_posix()}"

    first_engine = create_engine(database_url)

    try:
        Base.metadata.create_all(first_engine)

        with Session(first_engine) as session:
            session.add(
                ConversationSessionRow(
                    session_id="chat-101",
                )
            )
            session.flush()

            session.add(
                ConversationMessageRow(
                    item_id="message-101",
                    session_id="chat-101",
                    sequence_number=1,
                    role="user",
                    content="Can I return my shoes?",
                )
            )
            session.commit()
    finally:
        first_engine.dispose()

    # Open the saved database through a fresh engine.
    second_engine = create_engine(database_url)

    try:
        with Session(second_engine) as session:
            conversation = session.get(
                ConversationSessionRow,
                "chat-101",
            )
            message = session.scalar(
                select(ConversationMessageRow).where(
                    ConversationMessageRow.session_id
                    == "chat-101"
                )
            )

            assert conversation is not None
            assert message is not None
            assert message.content == "Can I return my shoes?"
            assert message.sequence_number == 1
            assert message.is_summary is False
            assert message.is_archived is False
    finally:
        second_engine.dispose()