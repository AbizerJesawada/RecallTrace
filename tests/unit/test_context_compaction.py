from dataclasses import replace

import pytest

from recalltrace.context.compaction import (
    StaleSummaryProposalError,
    SummaryNotUsefulError,
    UnsafeSummaryProposalError,
    apply_summary_proposal,
)
from recalltrace.context.filter import filter_context
from recalltrace.context.summary import (
    create_extractive_summary,
    validate_summary_text,
)
from recalltrace.context.working_memory import WorkingMemoryStore


def test_safe_summary_replaces_original_context() -> None:
    store = WorkingMemoryStore()

    store.add_item(
        session_id="session-101",
        role="user",
        content="Hello",
    )
    store.add_item(
        session_id="session-101",
        role="user",
        content="The item is personalized and defective.",
    )
    store.add_item(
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

    result = apply_summary_proposal(
        store=store,
        session_id="session-101",
        proposal=proposal,
    )

    current_context = store.get_context("session-101")

    assert result.removed_item_count == 4
    assert len(current_context) == 1
    assert current_context[0] == result.summary_item
    assert current_context[0].role == "tool"
    assert current_context[0].content == (
        proposal.summary_text
    )


def test_unsafe_summary_does_not_change_context() -> None:
    store = WorkingMemoryStore()

    store.add_item(
        session_id="session-101",
        role="user",
        content="The item is personalized and defective.",
    )
    store.add_item(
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

    original_context = store.get_context("session-101")

    filtered = filter_context(
        original_context,
        recent_item_count=1,
    )
    safe_proposal = create_extractive_summary(filtered)

    unsafe_text = "The return is eligible."
    unsafe_validation = validate_summary_text(
        summary_text=unsafe_text,
        selected_items=filtered.selected_items,
        protected_item_ids=filtered.protected_item_ids,
    )
    unsafe_proposal = replace(
        safe_proposal,
        summary_text=unsafe_text,
        summary_character_count=len(unsafe_text),
        validation=unsafe_validation,
    )

    with pytest.raises(UnsafeSummaryProposalError):
        apply_summary_proposal(
            store=store,
            session_id="session-101",
            proposal=unsafe_proposal,
        )

    assert store.get_context("session-101") == (
        original_context
    )


def test_new_message_makes_summary_stale() -> None:
    store = WorkingMemoryStore()

    store.add_item(
        session_id="session-101",
        role="user",
        content="The item is personalized.",
    )
    store.add_item(
        session_id="session-101",
        role="tool",
        content="Personalized items follow the return policy.",
    )
    store.add_item(
        session_id="session-101",
        role="assistant",
        content="I can evaluate the return.",
    )

    filtered = filter_context(
        store.get_context("session-101"),
        recent_item_count=1,
    )
    proposal = create_extractive_summary(filtered)

    new_message = store.add_item(
        session_id="session-101",
        role="user",
        content="The item was delivered 60 days ago.",
    )

    context_with_new_message = store.get_context(
        "session-101"
    )

    with pytest.raises(StaleSummaryProposalError):
        apply_summary_proposal(
            store=store,
            session_id="session-101",
            proposal=proposal,
        )

    final_context = store.get_context("session-101")

    assert final_context == context_with_new_message
    assert new_message in final_context


def test_unhelpful_single_item_summary_is_rejected() -> None:
    store = WorkingMemoryStore()

    original_item = store.add_item(
        session_id="session-101",
        role="user",
        content="Thanks",
    )

    filtered = filter_context(
        store.get_context("session-101"),
        recent_item_count=1,
    )
    proposal = create_extractive_summary(filtered)

    with pytest.raises(SummaryNotUsefulError):
        apply_summary_proposal(
            store=store,
            session_id="session-101",
            proposal=proposal,
        )

    assert store.get_context("session-101") == (
        original_item,
    )