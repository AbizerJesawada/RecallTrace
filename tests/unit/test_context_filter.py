import pytest

from recalltrace.context.filter import filter_context
from recalltrace.context.working_memory import WorkingMemoryStore


def test_filter_keeps_recent_and_excludes_old_noise() -> None:
    store = WorkingMemoryStore()

    store.add_item(
        session_id="session-101",
        role="user",
        content="Hello",
    )
    store.add_item(
        session_id="session-101",
        role="assistant",
        content="Nice to meet you",
    )
    store.add_item(
        session_id="session-101",
        role="user",
        content="Thanks",
    )

    result = filter_context(
        store.get_context("session-101"),
        recent_item_count=1,
    )

    assert [
        item.content
        for item in result.selected_items
    ] == ["Thanks"]

    assert [
        item.content
        for item in result.excluded_items
    ] == [
        "Hello",
        "Nice to meet you",
    ]

    assert result.original_item_count == 3
    assert result.selected_item_count == 1


def test_system_and_tool_items_are_protected() -> None:
    store = WorkingMemoryStore()

    system_item = store.add_item(
        session_id="session-101",
        role="system",
        content="Answer using retrieved evidence.",
    )
    tool_item = store.add_item(
        session_id="session-101",
        role="tool",
        content="Retrieved information",
    )
    store.add_item(
        session_id="session-101",
        role="user",
        content="Old casual message",
    )
    recent_item = store.add_item(
        session_id="session-101",
        role="assistant",
        content="Most recent response",
    )

    result = filter_context(
        store.get_context("session-101"),
        recent_item_count=1,
    )

    selected_ids = {
        item.item_id
        for item in result.selected_items
    }

    assert system_item.item_id in selected_ids
    assert tool_item.item_id in selected_ids
    assert recent_item.item_id in selected_ids


def test_critical_language_and_numbers_are_protected() -> None:
    store = WorkingMemoryStore()

    exception_item = store.add_item(
        session_id="session-101",
        role="user",
        content=(
            "Personalized items are not returnable "
            "except when defective."
        ),
    )
    numbered_item = store.add_item(
        session_id="session-101",
        role="user",
        content="The order was delivered 20 days ago.",
    )
    store.add_item(
        session_id="session-101",
        role="assistant",
        content="General conversation",
    )
    store.add_item(
        session_id="session-101",
        role="user",
        content="Thanks",
    )

    result = filter_context(
        store.get_context("session-101"),
        recent_item_count=1,
    )

    selected_ids = {
        item.item_id
        for item in result.selected_items
    }

    assert exception_item.item_id in selected_ids
    assert numbered_item.item_id in selected_ids
    assert set(result.protected_item_ids).issubset(
        selected_ids
    )


def test_filter_does_not_change_working_memory() -> None:
    store = WorkingMemoryStore()

    store.add_item(
        session_id="session-101",
        role="user",
        content="Hello",
    )
    store.add_item(
        session_id="session-101",
        role="user",
        content="Thanks",
    )

    original_context = store.get_context("session-101")

    filter_context(
        original_context,
        recent_item_count=1,
    )

    context_after_filtering = store.get_context(
        "session-101"
    )

    assert context_after_filtering == original_context


def test_invalid_recent_item_count_is_rejected() -> None:
    with pytest.raises(
        ValueError,
        match="recent_item_count must be at least 1",
    ):
        filter_context(
            [],
            recent_item_count=0,
        )

def test_damage_evidence_and_recovery_details_are_protected() -> None:
    store = WorkingMemoryStore()

    cracked_item = store.add_item(
        session_id="session-101",
        role="user",
        content="The personalized mug arrived cracked.",
    )
    evidence_item = store.add_item(
        session_id="session-101",
        role="user",
        content="The customer provided photograph evidence.",
    )
    replacement_item = store.add_item(
        session_id="session-101",
        role="assistant",
        content="The replacement was approved.",
    )
    time_item = store.add_item(
        session_id="session-101",
        role="user",
        content="The order arrived five days ago.",
    )
    store.add_item(
        session_id="session-101",
        role="user",
        content="Thanks for your help.",
    )

    result = filter_context(
        store.get_context("session-101"),
        recent_item_count=1,
    )

    protected_ids = set(result.protected_item_ids)

    assert cracked_item.item_id in protected_ids
    assert evidence_item.item_id in protected_ids
    assert replacement_item.item_id in protected_ids
    assert time_item.item_id in protected_ids