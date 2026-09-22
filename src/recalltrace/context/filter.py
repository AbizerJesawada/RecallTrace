import re
from collections.abc import Sequence
from dataclasses import dataclass

from recalltrace.context.working_memory import WorkingMemoryItem


PROTECTED_ROLES = {
    "system",
    "tool",
}

PROTECTED_LANGUAGE = re.compile(
    r"\b("
    r"must|never|not|except|unless|only|"
    r"before|after|within|deadline|"
    r"damaged|damage|defective|broken|cracked|"
    r"personalized|policy|"
    r"evidence|photo|photograph|proof|"
    r"approved|rejected|confirmed|"
    r"refund|replacement|"
    r"day|days|week|weeks|month|months|year|years"
    r")\b",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class ContextFilterResult:
    """A non-destructive proposal for reducing context."""

    selected_items: tuple[WorkingMemoryItem, ...]
    excluded_items: tuple[WorkingMemoryItem, ...]
    protected_item_ids: tuple[str, ...]
    original_item_count: int
    selected_item_count: int
    original_character_count: int
    selected_character_count: int


def is_protected_item(
    item: WorkingMemoryItem,
) -> bool:
    """Return whether an item contains safety-critical context."""

    if item.role in PROTECTED_ROLES:
        return True

    if PROTECTED_LANGUAGE.search(item.content):
        return True

    return any(
        character.isdigit()
        for character in item.content
    )


def filter_context(
    items: Sequence[WorkingMemoryItem],
    *,
    recent_item_count: int = 6,
) -> ContextFilterResult:
    """Create a safe filtering proposal without changing memory."""

    if recent_item_count < 1:
        raise ValueError(
            "recent_item_count must be at least 1"
        )

    item_list = list(items)

    recent_start = max(
        0,
        len(item_list) - recent_item_count,
    )

    selected: list[WorkingMemoryItem] = []
    excluded: list[WorkingMemoryItem] = []
    protected_ids: list[str] = []

    for index, item in enumerate(item_list):
        protected = is_protected_item(item)
        recent = index >= recent_start

        if protected:
            protected_ids.append(item.item_id)

        if protected or recent:
            selected.append(item)
        else:
            excluded.append(item)

    selected_ids = {
        item.item_id
        for item in selected
    }

    if not set(protected_ids).issubset(selected_ids):
        raise RuntimeError(
            "Context filtering removed a protected item."
        )

    return ContextFilterResult(
        selected_items=tuple(selected),
        excluded_items=tuple(excluded),
        protected_item_ids=tuple(protected_ids),
        original_item_count=len(item_list),
        selected_item_count=len(selected),
        original_character_count=sum(
            len(item.content)
            for item in item_list
        ),
        selected_character_count=sum(
            len(item.content)
            for item in selected
        ),
    )