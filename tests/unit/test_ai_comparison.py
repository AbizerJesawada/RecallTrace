from recalltrace.decision.ai_comparison import (
    compare_ai_memory_change,
)
from recalltrace.decision.models import (
    DecisionOutcome,
    DecisionRequest,
    DecisionResult,
)
from recalltrace.decision.ollama_provider import (
    OllamaDecisionError,
)
from recalltrace.decision.scenario_adapter import (
    build_decision_request,
)
from recalltrace.scenarios.loader import get_scenario_view


class FakeMemoryProvider:
    def __init__(self, fail_on_original: bool = False) -> None:
        self.fail_on_original = fail_on_original
        self.calls = 0

    def evaluate(self, request: DecisionRequest) -> DecisionResult:
        self.calls += 1

        memory = next(
            item.content
            for item in request.evidence
            if item.evidence_id == "MEM-POLICY-V2"
        )
        is_original = "only when defective" in memory

        if is_original and self.fail_on_original:
            raise OllamaDecisionError("Incomplete AI answer.")

        return DecisionResult(
            scenario_id=request.scenario_id,
            outcome=(
                DecisionOutcome.REJECT
                if is_original
                else DecisionOutcome.APPROVE
            ),
            reason="Decision based on the visible memory.",
            used_evidence_ids=("MEM-POLICY-V2",),
            missing_information=(),
            confidence=0.9,
            provider="fake-ai",
        )


def make_inputs():
    scenario = get_scenario_view("lost-exception")
    request = build_decision_request(scenario)
    return request, scenario.proposed_change


def test_detects_changed_answer() -> None:
    request, change = make_inputs()
    provider = FakeMemoryProvider()

    comparison = compare_ai_memory_change(
        request=request,
        change=change,
        provider=provider,
    )

    assert provider.calls == 2
    assert comparison.baseline.result.outcome == (
        DecisionOutcome.REJECT
    )
    assert comparison.candidate.result.outcome == (
        DecisionOutcome.APPROVE
    )
    assert comparison.outcome_changed is True


def test_broken_first_reply_does_not_stop_second_attempt() -> None:
    request, change = make_inputs()
    provider = FakeMemoryProvider(fail_on_original=True)

    comparison = compare_ai_memory_change(
        request=request,
        change=change,
        provider=provider,
    )

    assert provider.calls == 2
    assert comparison.baseline.result is None
    assert comparison.baseline.error == "Incomplete AI answer."
    assert comparison.candidate.result is not None
    assert comparison.outcome_changed is None