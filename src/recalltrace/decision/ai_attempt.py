from dataclasses import dataclass

from recalltrace.decision.models import (
    DecisionRequest,
    DecisionResult,
)
from recalltrace.decision.ollama_provider import (
    OllamaDecisionError,
)
from recalltrace.decision.provider import DecisionProvider


@dataclass(frozen=True, slots=True)
class DecisionAttempt:
    """One AI attempt that may succeed or fail validation."""

    result: DecisionResult | None
    error: str | None

    @property
    def succeeded(self) -> bool:
        return self.result is not None


def attempt_decision(
    *,
    request: DecisionRequest,
    provider: DecisionProvider,
) -> DecisionAttempt:
    """Keep a model failure separate from a valid decision."""

    try:
        result = provider.evaluate(request)
    except OllamaDecisionError as error:
        return DecisionAttempt(
            result=None,
            error=str(error),
        )

    return DecisionAttempt(
        result=result,
        error=None,
    )