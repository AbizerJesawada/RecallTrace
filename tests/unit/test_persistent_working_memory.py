import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from recalltrace.context.persistent_working_memory import (
    PersistentWorkingMemoryStore,
)
from recalltrace.context.session_store import get_conversation
from recalltrace.context.tables import (
    ConversationMessageRow,
    SummaryVersionRow,
)
from recalltrace.context.working_memory import (
    WorkingMemoryConflictError,
)
from recalltrace.database import Base


def create_store(database_path):
    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}"
    )
    Base.metadata.create_all(engine)

    session_factory = sessionmaker(
        bind=engine,
        expire_on_commit=False,
    )

    store = PersistentWorkingMemoryStore(
        session_factory=session_factory,
    )

    return store, engine


def test_messages_survive_store_restart(tmp_path) -> None:
    database_path = tmp_path / "persistent-memory.db"

    first_store, first_engine = create_store(
        database_path
    )

    first_message = first_store.add_item(
        session_id="chat-101",
        role="user",
        content="Can I return my shoes?",
    )
    first_store.add_item(
        session_id="chat-101",
        role="assistant",
        content="I will check the policy.",
    )

    first_engine.dispose()

    # Simulate restarting the application.
    second_store, second_engine = create_store(
        database_path
    )

    try:
        restored = second_store.get_context("chat-101")

        assert len(restored) == 2
        assert restored[0].item_id == first_message.item_id
        assert restored[0].content == (
            "Can I return my shoes?"
        )
        assert restored[1].content == (
            "I will check the policy."
        )
    finally:
        second_engine.dispose()


def test_persistent_sessions_remain_isolated(
    tmp_path,
) -> None:
    database_path = tmp_path / "isolated-memory.db"
    store, engine = create_store(database_path)

    try:
        store.add_item(
            session_id="chat-101",
            role="user",
            content="Shoes conversation",
        )
        store.add_item(
            session_id="chat-202",
            role="user",
            content="Phone conversation",
        )

        first_context = store.get_context("chat-101")
        second_context = store.get_context("chat-202")

        assert len(first_context) == 1
        assert first_context[0].content == (
            "Shoes conversation"
        )

        assert len(second_context) == 1
        assert second_context[0].content == (
            "Phone conversation"
        )
    finally:
        engine.dispose()


def test_clear_removes_saved_conversation(
    tmp_path,
) -> None:
    database_path = tmp_path / "clear-memory.db"
    store, engine = create_store(database_path)

    try:
        store.add_item(
            session_id="chat-101",
            role="user",
            content="First message",
        )
        store.add_item(
            session_id="chat-101",
            role="assistant",
            content="Second message",
        )

        removed_count = store.clear_session(
            "chat-101"
        )

        assert removed_count == 2
        assert store.get_context("chat-101") == ()

        with Session(engine) as database_session:
            conversation = get_conversation(
                database_session,
                "chat-101",
            )
            saved_messages = database_session.scalars(
                select(ConversationMessageRow).where(
                    ConversationMessageRow.session_id
                    == "chat-101"
                )
            ).all()

            assert conversation is None
            assert saved_messages == []
    finally:
        engine.dispose()


def test_rolling_summary_and_archives_survive_restart(
    tmp_path,
) -> None:
    database_path = tmp_path / "summary-memory.db"
    first_store, first_engine = create_store(
        database_path
    )

    original_items = [
        first_store.add_item(
            session_id="chat-101",
            role="user",
            content=f"Conversation message {label}",
        )
        for label in "abcdefghij"
    ]

    old_items = original_items[:4]
    recent_items = original_items[4:]

    replacement = first_store.replace_prefix_with_summary(
        session_id="chat-101",
        content="Summary of the older conversation.",
        summarized_item_ids=[
            item.item_id
            for item in old_items
        ],
        recent_item_ids=[
            item.item_id
            for item in recent_items
        ],
    )

    assert replacement.removed_item_count == 4

    first_engine.dispose()

    second_store, second_engine = create_store(
        database_path
    )

    try:
        restored = second_store.get_context("chat-101")

        assert len(restored) == 7
        assert restored[0].content == (
            "Summary of the older conversation."
        )
        assert restored[0].role == "tool"
        assert restored[1:] == tuple(recent_items)

        with Session(second_engine) as database_session:
            all_rows = database_session.scalars(
                select(ConversationMessageRow).where(
                    ConversationMessageRow.session_id
                    == "chat-101"
                )
            ).all()

            archived_ids = {
                row.item_id
                for row in all_rows
                if row.is_archived
            }

            assert archived_ids == {
                item.item_id
                for item in old_items
            }
            assert len(all_rows) == 11

            history_rows = database_session.scalars(
                select(SummaryVersionRow).where(
                    SummaryVersionRow.session_id
                    == "chat-101"
                )
            ).all()

            assert len(history_rows) == 1

            history = history_rows[0]

            assert history.version == 1
            assert history.source == "automatic"
            assert history.model_name == "granite4.2:8b"
            assert (
                history.summary_item_id
                == replacement.summary_item.item_id
            )
            assert history.archived_item_ids == [
                item.item_id
                for item in old_items
            ]
            assert history.original_item_count == 4
            assert history.is_rolled_back is False
    finally:
        second_engine.dispose()


def test_manual_summary_records_correct_history(
    tmp_path,
) -> None:
    database_path = tmp_path / "manual-summary.db"
    store, engine = create_store(database_path)

    try:
        first_item = store.add_item(
            session_id="chat-101",
            role="user",
            content="The customer asked about a return.",
        )
        second_item = store.add_item(
            session_id="chat-101",
            role="assistant",
            content="The agent checked the return policy.",
        )

        replacement = store.replace_session_with_item(
            session_id="chat-101",
            role="tool",
            content="The customer asked about a return.",
            expected_item_ids=[
                first_item.item_id,
                second_item.item_id,
            ],
        )

        context = store.get_context("chat-101")

        assert len(context) == 1
        assert (
            context[0].item_id
            == replacement.summary_item.item_id
        )

        with Session(engine) as database_session:
            history_rows = database_session.scalars(
                select(SummaryVersionRow).where(
                    SummaryVersionRow.session_id
                    == "chat-101"
                )
            ).all()

            assert len(history_rows) == 1

            history = history_rows[0]

            assert history.version == 1
            assert history.source == "manual"
            assert history.model_name == "extractive"
            assert history.archived_item_ids == [
                first_item.item_id,
                second_item.item_id,
            ]
            assert history.is_rolled_back is False
    finally:
        engine.dispose()


def test_new_message_prevents_stale_persistent_summary(
    tmp_path,
) -> None:
    database_path = tmp_path / "conflict-memory.db"
    store, engine = create_store(database_path)

    try:
        original_items = [
            store.add_item(
                session_id="chat-101",
                role="user",
                content=f"Conversation message {label}",
            )
            for label in "abcdefghij"
        ]

        old_items = original_items[:4]
        recent_items = original_items[4:]

        store.add_item(
            session_id="chat-101",
            role="user",
            content="A new message arrived.",
        )

        with pytest.raises(WorkingMemoryConflictError):
            store.replace_prefix_with_summary(
                session_id="chat-101",
                content="Outdated summary.",
                summarized_item_ids=[
                    item.item_id
                    for item in old_items
                ],
                recent_item_ids=[
                    item.item_id
                    for item in recent_items
                ],
            )

        context = store.get_context("chat-101")

        assert len(context) == 11
        assert context[-1].content == (
            "A new message arrived."
        )
        assert all(
            item.content != "Outdated summary."
            for item in context
        )
    finally:
        engine.dispose()

def test_persistent_store_rolls_back_summary(
    tmp_path,
) -> None:
    database_path = tmp_path / "store-rollback.db"
    store, engine = create_store(database_path)

    try:
        original_items = [
            store.add_item(
                session_id="chat-101",
                role="user",
                content=f"Message {number}",
            )
            for number in range(1, 5)
        ]

        old_items = original_items[:2]
        recent_items = original_items[2:]

        replacement = store.replace_prefix_with_summary(
            session_id="chat-101",
            content="Summary of messages 1 and 2.",
            summarized_item_ids=[
                item.item_id
                for item in old_items
            ],
            recent_item_ids=[
                item.item_id
                for item in recent_items
            ],
        )

        context_before = store.get_context("chat-101")

        assert len(context_before) == 3
        assert (
            context_before[0].item_id
            == replacement.summary_item.item_id
        )

        result = store.rollback_summary(
            session_id="chat-101",
            version=1,
        )

        context_after = store.get_context("chat-101")

        assert result.restored_item_count == 2
        assert len(context_after) == 4
        assert [
            item.item_id
            for item in context_after
        ] == [
            item.item_id
            for item in original_items
        ]

    finally:
        engine.dispose()