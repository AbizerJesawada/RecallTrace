from collections.abc import Sequence
from dataclasses import dataclass

from recalltrace.context.filter import ContextFilterResult
from recalltrace.context.working_memory import WorkingMemoryItem


@dataclass(frozen=True, slots=True)
class SummaryValidationResult:
    """Result of checking protected information."""

    is_safe: bool
    missing_protected_item_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ContextSummaryProposal:
    """A summary proposal that has not changed memory."""

    summary_text: str
    included_item_ids: tuple[str, ...]
    excluded_item_ids: tuple[str, ...]
    protected_item_ids: tuple[str, ...]
    validation: SummaryValidationResult
    original_character_count: int
    summary_character_count: int


def _normalize_text(text: str) -> str:
    return " ".join(text.casefold().split())


def validate_summary_text(
    *,
    summary_text: str,
    selected_items: Sequence[WorkingMemoryItem],
    protected_item_ids: Sequence[str],
) -> SummaryValidationResult:
    """Check that protected information appears in the summary."""

    normalized_summary = _normalize_text(summary_text)

    items_by_id = {
        item.item_id: item
        for item in selected_items
    }

    missing_ids: list[str] = []

    for item_id in protected_item_ids:
        item = items_by_id.get(item_id)

        if item is None:
            missing_ids.append(item_id)
            continue

        normalized_content = _normalize_text(item.content)

        if normalized_content not in normalized_summary:
            missing_ids.append(item_id)

    return SummaryValidationResult(
        is_safe=not missing_ids,
        missing_protected_item_ids=tuple(missing_ids),
    )


def create_extractive_summary(
    filter_result: ContextFilterResult,
) -> ContextSummaryProposal:
    """Create a summary using exact selected context."""

    summary_lines = [
        f"[{item.role}] {item.content}"
        for item in filter_result.selected_items
    ]
    summary_text = "\n".join(summary_lines)

    validation = validate_summary_text(
        summary_text=summary_text,
        selected_items=filter_result.selected_items,
        protected_item_ids=(
            filter_result.protected_item_ids
        ),
    )

    return ContextSummaryProposal(
        summary_text=summary_text,
        included_item_ids=tuple(
            item.item_id
            for item in filter_result.selected_items
        ),
        excluded_item_ids=tuple(
            item.item_id
            for item in filter_result.excluded_items
        ),
        protected_item_ids=(
            filter_result.protected_item_ids
        ),
        validation=validation,
        original_character_count=(
            filter_result.original_character_count
        ),
        summary_character_count=len(summary_text),
    )