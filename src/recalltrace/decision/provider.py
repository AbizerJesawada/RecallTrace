from typing import Protocol

from recalltrace.decision.models import (
    DecisionRequest,
    DecisionResult,
)


class DecisionProvider(Protocol):
    """Common interface for decision makers."""

    def evaluate(
        self,
        request: DecisionRequest,
    ) -> DecisionResult:
        ...