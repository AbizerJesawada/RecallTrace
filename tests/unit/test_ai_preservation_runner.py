import pytest

from recalltrace.decision.ai_preservation_runner import (
    run_ai_preservation_test,
)
from recalltrace.decision.models import (
    DecisionOutcome,
    DecisionRequest,
    DecisionResult,
)
from recalltrace.decision.ollama_provider import (
    OllamaDecisionError,
)
from recalltrace.scenarios.loader import ScenarioNotFoundError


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
        original = "only when defective" in memory

        if original and self.fail_on_original:
            raise OllamaDecisionError("Incomplete AI answer.")

        return DecisionResult(
            scenario_id=request.scenario_id,
            outcome=(
                DecisionOutcome.REJECT
                if original
                else DecisionOutcome.APPROVE
            ),
            reason="Decision based on visible memory.",
            used_evidence_ids=("MEM-POLICY-V2",),
            missing_information=(),
            confidence=0.9,
            provider="fake-ai",
        )


def test_reports_wrong_decision_after_bad_summary() -> None:
    provider = FakeMemoryProvider()

    report = run_ai_preservation_test(
        scenario_id="lost-exception",
        provider=provider,
    )

    assert provider.calls == 2
    assert report.comparison.outcome_changed is True
    assert report.assessment.baseline_matches_expected is True
    assert report.assessment.candidate_matches_expected is False
    assert report.assessment.introduced_wrong_decision is True


def test_reports_unknown_when_original_ai_reply_fails() -> None:
    provider = FakeMemoryProvider(fail_on_original=True)

    report = run_ai_preservation_test(
        scenario_id="lost-exception",
        provider=provider,
    )

    assert provider.calls == 2
    assert report.comparison.baseline.error == (
        "Incomplete AI answer."
    )
    assert report.comparison.candidate.result is not None
    assert report.comparison.outcome_changed is None
    assert report.assessment.introduced_wrong_decision is None


def test_unknown_scenario_is_rejected() -> None:
    with pytest.raises(ScenarioNotFoundError):
        run_ai_preservation_test(
            scenario_id="does-not-exist",
            provider=FakeMemoryProvider(),
        )