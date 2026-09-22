from recalltrace.context.filter import filter_context
from recalltrace.context.summary import (
    create_extractive_summary,
    validate_summary_text,
)
from recalltrace.context.working_memory import WorkingMemoryStore


def test_extractive_summary_preserves_protected_context() -> None:
    store = WorkingMemoryStore()

    store.add_item(
        session_id="session-101",
        role="user",
        content="Hello",
    )
    protected_fact = store.add_item(
        session_id="session-101",
        role="user",
        content="The item is personalized and defective.",
    )
    tool_evidence = store.add_item(
        session_id="session-101",
        role="tool",
        content=(
            "Defective personalized items may be returned."
        ),
    )
    store.add_item(
        session_id="session-101",
        role="assistant",
        content="The return is eligible.",
    )

    filtered = filter_context(
        store.get_context("session-101"),
        recent_item_count=1,
    )
    proposal = create_extractive_summary(filtered)

    assert proposal.validation.is_safe is True
    assert (
        proposal.validation.missing_protected_item_ids
        == ()
    )
    assert protected_fact.content in proposal.summary_text
    assert tool_evidence.content in proposal.summary_text
    assert "Hello" not in proposal.summary_text


def test_unsafe_summary_reports_missing_protected_items() -> None:
    store = WorkingMemoryStore()

    protected_fact = store.add_item(
        session_id="session-101",
        role="user",
        content="The item is personalized and defective.",
    )
    tool_evidence = store.add_item(
        session_id="session-101",
        role="tool",
        content=(
            "Defective personalized items may be returned."
        ),
    )
    store.add_item(
        session_id="session-101",
        role="assistant",
        content="The return is eligible.",
    )

    filtered = filter_context(
        store.get_context("session-101"),
        recent_item_count=1,
    )

    validation = validate_summary_text(
        summary_text="The return is eligible.",
        selected_items=filtered.selected_items,
        protected_item_ids=filtered.protected_item_ids,
    )

    assert validation.is_safe is False
    assert set(
        validation.missing_protected_item_ids
    ) == {
        protected_fact.item_id,
        tool_evidence.item_id,
    }


def test_validation_ignores_case_and_extra_spaces() -> None:
    store = WorkingMemoryStore()

    tool_item = store.add_item(
        session_id="session-101",
        role="tool",
        content="Returns are allowed within 30 days.",
    )

    validation = validate_summary_text(
        summary_text=(
            "RETURNS   ARE ALLOWED WITHIN 30 DAYS."
        ),
        selected_items=(tool_item,),
        protected_item_ids=(tool_item.item_id,),
    )

    assert validation.is_safe is True
    assert validation.missing_protected_item_ids == ()


def test_summary_creation_does_not_change_working_memory() -> None:
    store = WorkingMemoryStore()

    store.add_item(
        session_id="session-101",
        role="user",
        content="Hello",
    )
    store.add_item(
        session_id="session-101",
        role="tool",
        content="Returns are allowed within 30 days.",
    )

    original_context = store.get_context("session-101")

    filtered = filter_context(
        original_context,
        recent_item_count=1,
    )
    proposal = create_extractive_summary(filtered)

    context_after_summary = store.get_context(
        "session-101"
    )

    assert proposal.validation.is_safe is True
    assert context_after_summary == original_context
    assert proposal.original_character_count == sum(
        len(item.content)
        for item in original_context
    )
    assert proposal.summary_character_count == len(
        proposal.summary_text
    )