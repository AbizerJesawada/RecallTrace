from recalltrace.decision.ai_attempt import attempt_decision
from recalltrace.decision.models import (
    DecisionOutcome,
    DecisionRequest,
    DecisionResult,
)
from recalltrace.decision.ollama_provider import (
    OllamaDecisionError,
)


class ValidProvider:
    def evaluate(self, request: DecisionRequest) -> DecisionResult:
        return DecisionResult(
            scenario_id=request.scenario_id,
            outcome=DecisionOutcome.REJECT,
            reason="The item is not eligible.",
            used_evidence_ids=(),
            missing_information=(),
            confidence=0.9,
            provider="fake-ai",
        )


class FailingProvider:
    def evaluate(self, request: DecisionRequest) -> DecisionResult:
        raise OllamaDecisionError(
            "The AI reply was incomplete."
        )


def make_request() -> DecisionRequest:
    return DecisionRequest(
        scenario_id="demo",
        question="Can this item be returned?",
        evidence=(),
    )


def test_keeps_valid_answer() -> None:
    attempt = attempt_decision(
        request=make_request(),
        provider=ValidProvider(),
    )

    assert attempt.succeeded is True
    assert attempt.result is not None
    assert attempt.result.outcome == DecisionOutcome.REJECT
    assert attempt.error is None


def test_records_broken_ai_reply_as_failure() -> None:
    attempt = attempt_decision(
        request=make_request(),
        provider=FailingProvider(),
    )

    assert attempt.succeeded is False
    assert attempt.result is None
    assert attempt.error == "The AI reply was incomplete."