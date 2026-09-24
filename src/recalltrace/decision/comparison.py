from dataclasses import dataclass

from recalltrace.decision.memory_change import (
    preview_memory_change,
)
from recalltrace.decision.models import (
    DecisionRequest,
    DecisionResult,
)
from recalltrace.decision.provider import DecisionProvider
from recalltrace.scenarios.models import ProposedMemoryChange


@dataclass(frozen=True, slots=True)
class DecisionComparison:
    baseline: DecisionResult
    candidate: DecisionResult
    outcome_changed: bool
    new_missing_information: tuple[str, ...]
    target_memory_used: bool


def compare_memory_change(
    *,
    request: DecisionRequest,
    change: ProposedMemoryChange,
    provider: DecisionProvider,
) -> DecisionComparison:
    """Compare decisions before and after a proposed change."""

    candidate_request = preview_memory_change(
        request=request,
        change=change,
    )

    baseline = provider.evaluate(request)
    candidate = provider.evaluate(candidate_request)

    used_ids = set(
        baseline.used_evidence_ids
        + candidate.used_evidence_ids
    )

    return DecisionComparison(
        baseline=baseline,
        candidate=candidate,
        outcome_changed=(
            baseline.outcome != candidate.outcome
        ),
        new_missing_information=tuple(
            item
            for item in candidate.missing_information
            if item not in baseline.missing_information
        ),
        target_memory_used=any(
            memory_id in used_ids
            for memory_id in change.target_memory_ids
        ),
    )