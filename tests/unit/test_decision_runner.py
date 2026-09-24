from recalltrace.decision.models import (
    DecisionOutcome,
    DecisionRequest,
    DecisionResult,
)
from recalltrace.decision.runner import run_scenario_decision


class RecordingProvider:
    def __init__(self) -> None:
        self.received_request: DecisionRequest | None = None

    def evaluate(
        self,
        request: DecisionRequest,
    ) -> DecisionResult:
        self.received_request = request

        return DecisionResult(
            scenario_id=request.scenario_id,
            outcome=DecisionOutcome.REJECT,
            reason="Test provider decision.",
            used_evidence_ids=(),
            missing_information=(),
            confidence=1.0,
            provider="test-provider",
        )


def test_runner_loads_scenario_and_calls_provider() -> None:
    provider = RecordingProvider()

    result = run_scenario_decision(
        scenario_id="outdated-context",
        provider=provider,
    )

    assert provider.received_request is not None
    assert (
        provider.received_request.scenario_id
        == "outdated-context"
    )
    assert provider.received_request.order is not None
    assert provider.received_request.policies
    assert result.outcome == DecisionOutcome.REJECT
    assert result.provider == "test-provider"