from collections.abc import Sequence
from dataclasses import dataclass

from recalltrace.context.filter import is_protected_item
from recalltrace.context.working_memory import (
    WorkingMemoryItem,
)


@dataclass(frozen=True, slots=True)
class ProtectedSummary:
    """A model summary with protected facts preserved."""

    summary_text: str
    protected_item_ids: tuple[str, ...]
    appended_fact_count: int


def _normalize_text(text: str) -> str:
    return " ".join(text.casefold().split())


def protect_rolling_summary(
    *,
    model_summary: str,
    original_items: Sequence[WorkingMemoryItem],
) -> ProtectedSummary:
    """Add missing protected facts to a model summary."""

    clean_summary = model_summary.strip()

    if not clean_summary:
        raise ValueError("model_summary cannot be empty")

    protected_items = tuple(
        item
        for item in original_items
        if is_protected_item(item)
    )

    final_parts = [clean_summary]
    normalized_summary = _normalize_text(clean_summary)
    appended_fact_count = 0

    for item in protected_items:
        normalized_fact = _normalize_text(item.content)

        if normalized_fact in normalized_summary:
            continue

        final_parts.append(
            f"[protected fact] {item.content}"
        )
        normalized_summary = (
            f"{normalized_summary} {normalized_fact}"
        )
        appended_fact_count += 1

    return ProtectedSummary(
        summary_text="\n".join(final_parts),
        protected_item_ids=tuple(
            item.item_id
            for item in protected_items
        ),
        appended_fact_count=appended_fact_count,
    )