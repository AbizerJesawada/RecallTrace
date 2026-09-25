from dataclasses import dataclass

from recalltrace.decision.ai_attempt import (
    DecisionAttempt,
    attempt_decision,
)
from recalltrace.decision.memory_change import (
    preview_memory_change,
)
from recalltrace.decision.models import DecisionRequest
from recalltrace.decision.provider import DecisionProvider
from recalltrace.scenarios.models import ProposedMemoryChange


@dataclass(frozen=True, slots=True)
class AIComparison:
    """AI attempts before and after a proposed memory change."""

    baseline: DecisionAttempt
    candidate: DecisionAttempt

    @property
    def outcome_changed(self) -> bool | None:
        if (
            self.baseline.result is None
            or self.candidate.result is None
        ):
            return None

        return (
            self.baseline.result.outcome
            != self.candidate.result.outcome
        )


def compare_ai_memory_change(
    *,
    request: DecisionRequest,
    change: ProposedMemoryChange,
    provider: DecisionProvider,
) -> AIComparison:
    """Try both versions, even if one AI reply fails."""

    changed_request = preview_memory_change(
        request=request,
        change=change,
    )

    baseline = attempt_decision(
        request=request,
        provider=provider,
    )
    candidate = attempt_decision(
        request=changed_request,
        provider=provider,
    )

    return AIComparison(
        baseline=baseline,
        candidate=candidate,
    )