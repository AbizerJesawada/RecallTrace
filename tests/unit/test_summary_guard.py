import pytest

from recalltrace.context.summary_guard import (
    protect_rolling_summary,
)
from recalltrace.context.working_memory import (
    WorkingMemoryStore,
)


def test_adds_missing_protected_fact() -> None:
    store = WorkingMemoryStore()

    protected_item = store.add_item(
        session_id="demo",
        role="user",
        content=(
            "Personalized products are not returnable "
            "except when damaged."
        ),
    )

    result = protect_rolling_summary(
        model_summary="The customer discussed a return.",
        original_items=store.get_context("demo"),
    )

    assert protected_item.content in result.summary_text
    assert result.appended_fact_count == 1
    assert protected_item.item_id in (
        result.protected_item_ids
    )


def test_does_not_duplicate_existing_protected_fact() -> None:
    store = WorkingMemoryStore()

    protected_item = store.add_item(
        session_id="demo",
        role="user",
        content="Returns are allowed within 30 days.",
    )

    result = protect_rolling_summary(
        model_summary=protected_item.content,
        original_items=store.get_context("demo"),
    )

    assert result.appended_fact_count == 0
    assert result.summary_text.count(
        protected_item.content
    ) == 1


def test_does_not_add_unprotected_casual_message() -> None:
    store = WorkingMemoryStore()

    casual_item = store.add_item(
        session_id="demo",
        role="user",
        content="Hello, how are you?",
    )

    result = protect_rolling_summary(
        model_summary="The customer greeted the agent.",
        original_items=store.get_context("demo"),
    )

    assert casual_item.content not in result.summary_text
    assert result.appended_fact_count == 0


def test_rejects_empty_model_summary() -> None:
    with pytest.raises(ValueError):
        protect_rolling_summary(
            model_summary="   ",
            original_items=(),
        )