import pytest

from recalltrace.context.working_memory import (
    InvalidWorkingMemoryError,
    WorkingMemoryCapacityError,
    WorkingMemoryStore,
)


def test_items_are_stored_in_conversation_order() -> None:
    store = WorkingMemoryStore()

    first = store.add_item(
        session_id="session-101",
        role="user",
        content="What is the return policy?",
    )
    second = store.add_item(
        session_id="session-101",
        role="tool",
        content="Returns are allowed within 30 days.",
    )

    context = store.get_context("session-101")
    usage = store.get_usage("session-101")

    assert context == (first, second)
    assert usage.item_count == 2
    assert usage.character_count == (
        len(first.content) + len(second.content)
    )


def test_sessions_are_isolated() -> None:
    store = WorkingMemoryStore()

    store.add_item(
        session_id="session-101",
        role="user",
        content="What is the return policy?",
    )
    store.add_item(
        session_id="session-202",
        role="user",
        content="Where is my order?",
    )

    first_context = store.get_context("session-101")
    second_context = store.get_context("session-202")

    assert len(first_context) == 1
    assert len(second_context) == 1
    assert first_context[0].content == (
        "What is the return policy?"
    )
    assert second_context[0].content == (
        "Where is my order?"
    )


def test_clear_removes_only_the_requested_session() -> None:
    store = WorkingMemoryStore()

    store.add_item(
        session_id="session-101",
        role="user",
        content="First conversation",
    )
    store.add_item(
        session_id="session-202",
        role="user",
        content="Second conversation",
    )

    removed_count = store.clear_session("session-101")

    assert removed_count == 1
    assert store.get_context("session-101") == ()
    assert len(store.get_context("session-202")) == 1


def test_item_limit_does_not_silently_remove_context() -> None:
    store = WorkingMemoryStore(
        maximum_items=2,
        maximum_characters=100,
    )

    store.add_item(
        session_id="session-101",
        role="user",
        content="First item",
    )
    store.add_item(
        session_id="session-101",
        role="assistant",
        content="Second item",
    )

    with pytest.raises(WorkingMemoryCapacityError):
        store.add_item(
            session_id="session-101",
            role="user",
            content="Third item",
        )

    context = store.get_context("session-101")

    assert len(context) == 2
    assert context[0].content == "First item"
    assert context[1].content == "Second item"


def test_character_limit_preserves_existing_context() -> None:
    store = WorkingMemoryStore(
        maximum_items=10,
        maximum_characters=10,
    )

    store.add_item(
        session_id="session-101",
        role="user",
        content="12345",
    )
    store.add_item(
        session_id="session-101",
        role="assistant",
        content="67890",
    )

    with pytest.raises(WorkingMemoryCapacityError):
        store.add_item(
            session_id="session-101",
            role="tool",
            content="x",
        )

    usage = store.get_usage("session-101")

    assert usage.item_count == 2
    assert usage.character_count == 10


def test_invalid_working_memory_input_is_rejected() -> None:
    store = WorkingMemoryStore()

    with pytest.raises(InvalidWorkingMemoryError):
        store.add_item(
            session_id="",
            role="user",
            content="Hello",
        )

    with pytest.raises(InvalidWorkingMemoryError):
        store.add_item(
            session_id="session-101",
            role="unknown",
            content="Hello",
        )

    with pytest.raises(InvalidWorkingMemoryError):
        store.add_item(
            session_id="session-101",
            role="user",
            content="   ",
        )