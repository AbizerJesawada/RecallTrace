from collections.abc import Callable, Sequence
from dataclasses import dataclass

from recalltrace.context.filter import is_protected_item
from recalltrace.context.summary_guard import (
    protect_rolling_summary,
)
from recalltrace.context.working_memory import (
    WorkingMemoryItem,
    WorkingMemoryStore,
    WorkingMemoryUsage,
)


@dataclass(frozen=True, slots=True)
class RollingSummaryPolicy:
    """Rules that decide when automatic summarization is needed."""

    item_threshold: float = 0.75
    character_threshold: float = 0.75
    recent_item_count: int = 6
    minimum_items_to_summarize: int = 2

    def __post_init__(self) -> None:
        if not 0 < self.item_threshold <= 1:
            raise ValueError(
                "item_threshold must be between 0 and 1"
            )

        if not 0 < self.character_threshold <= 1:
            raise ValueError(
                "character_threshold must be between 0 and 1"
            )

        if self.recent_item_count < 1:
            raise ValueError(
                "recent_item_count must be at least 1"
            )

        if self.minimum_items_to_summarize < 1:
            raise ValueError(
                "minimum_items_to_summarize must be at least 1"
            )


@dataclass(frozen=True, slots=True)
class RollingSummaryDecision:
    """The result of checking working-memory usage."""

    should_summarize: bool
    reason: str
    item_usage_ratio: float
    character_usage_ratio: float


@dataclass(frozen=True, slots=True)
class RollingSummaryWindow:
    """Older items to summarize and recent items to preserve."""

    items_to_summarize: tuple[WorkingMemoryItem, ...]
    recent_items: tuple[WorkingMemoryItem, ...]


class RollingSummaryNotUsefulError(RuntimeError):
    """Raised when a generated summary does not reduce memory."""


@dataclass(frozen=True, slots=True)
class RollingSummaryResult:
    """Result of an automatic rolling-summary check."""

    summary_applied: bool
    decision: RollingSummaryDecision
    summary_item: WorkingMemoryItem | None
    summarized_item_count: int
    preserved_item_count: int


SummaryGenerator = Callable[
    [Sequence[WorkingMemoryItem]],
    str,
]


def evaluate_rolling_summary(
    *,
    usage: WorkingMemoryUsage,
    policy: RollingSummaryPolicy,
) -> RollingSummaryDecision:
    """Decide whether the conversation needs summarization."""

    item_usage_ratio = (
        usage.item_count / usage.maximum_items
    )
    character_usage_ratio = (
        usage.character_count / usage.maximum_characters
    )

    enough_old_items = (
        usage.item_count - policy.recent_item_count
        >= policy.minimum_items_to_summarize
    )

    item_limit_reached = (
        item_usage_ratio >= policy.item_threshold
    )
    character_limit_reached = (
        character_usage_ratio
        >= policy.character_threshold
    )

    if not enough_old_items:
        reason = "Not enough old messages to summarize."
        should_summarize = False
    elif item_limit_reached:
        reason = "Working-memory item threshold reached."
        should_summarize = True
    elif character_limit_reached:
        reason = "Working-memory character threshold reached."
        should_summarize = True
    else:
        reason = "Working memory is below summary thresholds."
        should_summarize = False

    return RollingSummaryDecision(
        should_summarize=should_summarize,
        reason=reason,
        item_usage_ratio=item_usage_ratio,
        character_usage_ratio=character_usage_ratio,
    )


def select_rolling_summary_window(
    *,
    items: Sequence[WorkingMemoryItem],
    policy: RollingSummaryPolicy,
) -> RollingSummaryWindow:
    """Separate older messages from recent messages."""

    if len(items) <= policy.recent_item_count:
        return RollingSummaryWindow(
            items_to_summarize=(),
            recent_items=tuple(items),
        )

    split_position = (
        len(items) - policy.recent_item_count
    )

    items_to_summarize = tuple(
        items[:split_position]
    )
    recent_items = tuple(
        items[split_position:]
    )

    if (
        len(items_to_summarize)
        < policy.minimum_items_to_summarize
    ):
        return RollingSummaryWindow(
            items_to_summarize=(),
            recent_items=tuple(items),
        )

    return RollingSummaryWindow(
        items_to_summarize=items_to_summarize,
        recent_items=recent_items,
    )


def apply_rolling_summary_if_needed(
    *,
    store: WorkingMemoryStore,
    session_id: str,
    policy: RollingSummaryPolicy,
    summary_generator: SummaryGenerator,
) -> RollingSummaryResult:
    """Automatically summarize older messages when needed."""

    usage = store.get_usage(session_id)

    decision = evaluate_rolling_summary(
        usage=usage,
        policy=policy,
    )

    if not decision.should_summarize:
        return RollingSummaryResult(
            summary_applied=False,
            decision=decision,
            summary_item=None,
            summarized_item_count=0,
            preserved_item_count=usage.item_count,
        )

    window = select_rolling_summary_window(
        items=store.get_context(session_id),
        policy=policy,
    )

    if not window.items_to_summarize:
        return RollingSummaryResult(
            summary_applied=False,
            decision=decision,
            summary_item=None,
            summarized_item_count=0,
            preserved_item_count=len(
                window.recent_items
            ),
        )

    summarizable_items = tuple(
        item
        for item in window.items_to_summarize
        if not is_protected_item(item)
    )

    if summarizable_items:
        model_summary = summary_generator(
            summarizable_items
        ).strip()
    else:
        model_summary = "Protected facts retained."

    if not model_summary:
        raise RollingSummaryNotUsefulError(
            "Generated summary cannot be empty."
        )

    protected_summary = protect_rolling_summary(
        model_summary=model_summary,
        original_items=window.items_to_summarize,
    )

    summary_text = protected_summary.summary_text

    original_character_count = sum(
        len(item.content)
        for item in window.items_to_summarize
    )

    if len(summary_text) >= original_character_count:
        raise RollingSummaryNotUsefulError(
            "Generated summary does not reduce memory."
        )

    replacement = store.replace_prefix_with_summary(
        session_id=session_id,
        content=summary_text,
        summarized_item_ids=[
            item.item_id
            for item in window.items_to_summarize
        ],
        recent_item_ids=[
            item.item_id
            for item in window.recent_items
        ],
    )

    return RollingSummaryResult(
        summary_applied=True,
        decision=decision,
        summary_item=replacement.summary_item,
        summarized_item_count=(
            replacement.removed_item_count
        ),
        preserved_item_count=len(
            window.recent_items
        ),
    )