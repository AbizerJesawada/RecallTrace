import pytest

from recalltrace.context.rolling_summary import (
    RollingSummaryNotUsefulError,
    RollingSummaryPolicy,
    apply_rolling_summary_if_needed,
    evaluate_rolling_summary,
    select_rolling_summary_window,
)
from recalltrace.context.working_memory import (
    WorkingMemoryConflictError,
    WorkingMemoryStore,
    WorkingMemoryUsage,
)


def make_usage(
    *,
    item_count: int,
    character_count: int,
) -> WorkingMemoryUsage:
    return WorkingMemoryUsage(
        item_count=item_count,
        character_count=character_count,
        maximum_items=20,
        maximum_characters=8_000,
    )


def test_no_summary_below_thresholds() -> None:
    usage = make_usage(
        item_count=10,
        character_count=3_000,
    )

    decision = evaluate_rolling_summary(
        usage=usage,
        policy=RollingSummaryPolicy(),
    )

    assert decision.should_summarize is False


def test_item_alarm_triggers_summary() -> None:
    usage = make_usage(
        item_count=15,
        character_count=3_000,
    )

    decision = evaluate_rolling_summary(
        usage=usage,
        policy=RollingSummaryPolicy(),
    )

    assert decision.should_summarize is True
    assert "item threshold" in decision.reason


def test_character_alarm_triggers_summary() -> None:
    usage = make_usage(
        item_count=10,
        character_count=6_000,
    )

    decision = evaluate_rolling_summary(
        usage=usage,
        policy=RollingSummaryPolicy(),
    )

    assert decision.should_summarize is True
    assert "character threshold" in decision.reason


def test_invalid_threshold_is_rejected() -> None:
    with pytest.raises(ValueError):
        RollingSummaryPolicy(item_threshold=1.5)


def test_selects_old_messages_for_summary() -> None:
    store = WorkingMemoryStore()

    for number in range(10):
        store.add_item(
            session_id="demo",
            role="user",
            content=f"Message {number + 1}",
        )

    window = select_rolling_summary_window(
        items=store.get_context("demo"),
        policy=RollingSummaryPolicy(
            recent_item_count=6,
        ),
    )

    assert len(window.items_to_summarize) == 4
    assert len(window.recent_items) == 6

    assert (
        window.items_to_summarize[0].content
        == "Message 1"
    )
    assert window.recent_items[0].content == "Message 5"
    assert window.recent_items[-1].content == "Message 10"


def test_keeps_everything_when_conversation_is_short() -> None:
    store = WorkingMemoryStore()

    for number in range(5):
        store.add_item(
            session_id="demo",
            role="user",
            content=f"Message {number + 1}",
        )

    window = select_rolling_summary_window(
        items=store.get_context("demo"),
        policy=RollingSummaryPolicy(
            recent_item_count=6,
        ),
    )

    assert window.items_to_summarize == ()
    assert len(window.recent_items) == 5


def test_automatically_applies_rolling_summary() -> None:
    store = WorkingMemoryStore()

    for label in "abcdefghijklmno":
        store.add_item(
            session_id="demo",
            role="user",
            content=(
                f"Conversation detail {label} contains "
                "useful background information."
            ),
        )

    def fake_summary_generator(items) -> str:
        assert len(items) == 9
        return "Short summary of the older conversation."

    result = apply_rolling_summary_if_needed(
        store=store,
        session_id="demo",
        policy=RollingSummaryPolicy(),
        summary_generator=fake_summary_generator,
    )

    updated_context = store.get_context("demo")

    assert result.summary_applied is True
    assert result.summarized_item_count == 9
    assert result.preserved_item_count == 6
    assert len(updated_context) == 7
    assert (
        updated_context[0].content
        == "Short summary of the older conversation."
    )


def test_rejects_summary_that_is_not_shorter() -> None:
    store = WorkingMemoryStore()

    for number in range(15):
        store.add_item(
            session_id="demo",
            role="user",
            content=f"Short message {number + 1}.",
        )

    def oversized_summary_generator(items) -> str:
        original_size = sum(
            len(item.content)
            for item in items
        )
        return "X" * original_size

    with pytest.raises(RollingSummaryNotUsefulError):
        apply_rolling_summary_if_needed(
            store=store,
            session_id="demo",
            policy=RollingSummaryPolicy(),
            summary_generator=oversized_summary_generator,
        )


def test_new_message_causes_safe_summary_conflict() -> None:
    store = WorkingMemoryStore()

    for label in "abcdefghijklmno":
        store.add_item(
            session_id="demo",
            role="user",
            content=(
                f"Conversation detail {label} contains "
                "useful background information."
            ),
        )

    def generator_with_new_message(items) -> str:
        store.add_item(
            session_id="demo",
            role="user",
            content="A new message arrived.",
        )
        return "Summary created from an old conversation."

    with pytest.raises(WorkingMemoryConflictError):
        apply_rolling_summary_if_needed(
            store=store,
            session_id="demo",
            policy=RollingSummaryPolicy(),
            summary_generator=generator_with_new_message,
        )

    context = store.get_context("demo")

    assert len(context) == 16
    assert context[-1].content == "A new message arrived."


def test_rolling_summary_preserves_protected_fact() -> None:
    store = WorkingMemoryStore()

    protected_text = (
        "Personalized products are not returnable "
        "except when damaged."
    )

    store.add_item(
        session_id="demo",
        role="user",
        content=protected_text,
    )

    for label in "abcdefgh":
        store.add_item(
            session_id="demo",
            role="user",
            content=(
                f"Older casual discussion {label} "
                "with additional background information."
            ),
        )

    for label in "ijklmn":
        store.add_item(
            session_id="demo",
            role="user",
            content=f"Recent message {label}.",
        )

    result = apply_rolling_summary_if_needed(
        store=store,
        session_id="demo",
        policy=RollingSummaryPolicy(),
        summary_generator=lambda items: (
            "The customer discussed a product return."
        ),
    )

    context = store.get_context("demo")

    assert result.summary_applied is True
    assert protected_text in context[0].content