from dataclasses import dataclass

from recalltrace.context.summary import (
    ContextSummaryProposal,
)
from recalltrace.context.working_memory import (
    WorkingMemoryConflictError,
    WorkingMemoryItem,
    WorkingMemoryStore,
)


class UnsafeSummaryProposalError(RuntimeError):
    """Raised when protected context is missing."""


class StaleSummaryProposalError(RuntimeError):
    """Raised when the conversation changed."""


class SummaryNotUsefulError(RuntimeError):
    """Raised when a summary does not reduce context."""


@dataclass(frozen=True, slots=True)
class ContextCompactionResult:
    """Result of safely applying one summary."""

    summary_item: WorkingMemoryItem
    removed_item_count: int
    original_character_count: int
    summary_character_count: int


def apply_summary_proposal(
    *,
    store: WorkingMemoryStore,
    session_id: str,
    proposal: ContextSummaryProposal,
) -> ContextCompactionResult:
    """Apply a safe and current summary proposal."""

    if not proposal.validation.is_safe:
        raise UnsafeSummaryProposalError(
            "Summary is missing protected context."
        )

    if not proposal.summary_text.strip():
        raise UnsafeSummaryProposalError(
            "Summary cannot be empty."
        )

    proposal_item_ids = (
        proposal.included_item_ids
        + proposal.excluded_item_ids
    )

    if len(set(proposal_item_ids)) != len(
        proposal_item_ids
    ):
        raise UnsafeSummaryProposalError(
            "Summary proposal contains duplicate item IDs."
        )

    current_items = store.get_context(session_id)
    current_item_ids = tuple(
        item.item_id
        for item in current_items
    )

    if (
        len(current_item_ids) != len(proposal_item_ids)
        or set(current_item_ids) != set(proposal_item_ids)
    ):
        raise StaleSummaryProposalError(
            "Working memory changed after the "
            "summary proposal was created."
        )

    if (
        len(current_items) <= 1
        and proposal.summary_character_count
        >= proposal.original_character_count
    ):
        raise SummaryNotUsefulError(
            "Summary does not reduce the context."
        )

    try:
        replacement = store.replace_session_with_item(
            session_id=session_id,
            role="tool",
            content=proposal.summary_text,
            expected_item_ids=current_item_ids,
        )
    except WorkingMemoryConflictError as error:
        raise StaleSummaryProposalError(
            "Working memory changed while the "
            "summary was being applied."
        ) from error

    return ContextCompactionResult(
        summary_item=replacement.summary_item,
        removed_item_count=(
            replacement.removed_item_count
        ),
        original_character_count=(
            proposal.original_character_count
        ),
        summary_character_count=(
            proposal.summary_character_count
        ),
    )