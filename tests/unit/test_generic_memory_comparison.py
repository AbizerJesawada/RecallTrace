from recalltrace.decision.ai_comparison import compare_ai_memory_change
from recalltrace.decision.checks import run_decision_checks
from recalltrace.decision.models import (
    DecisionEvidence,
    DecisionOutcome,
    DecisionRequest,
    DecisionResult,
    EvidenceType,
)
from recalltrace.scenarios.models import ProposedMemoryChange


class LibraryDecisionProvider:
    def evaluate(self, request: DecisionRequest) -> DecisionResult:
        memory = next(
            item.content
            for item in request.evidence
            if item.evidence_id == "project-python-version"
        )
        return DecisionResult(
            scenario_id=request.scenario_id,
            outcome=(
                DecisionOutcome.APPROVE
                if "Python 3.11" in memory
                else DecisionOutcome.REJECT
            ),
            reason="Decision based on project memory.",
            used_evidence_ids=("project-python-version",),
            missing_information=(),
            confidence=0.8,
            provider="test-provider",
        )


def test_non_shop_memory_change_can_be_compared() -> None:
    request = DecisionRequest(
        scenario_id="library-upgrade",
        question="Should this project use the new library?",
        evidence=(
            DecisionEvidence(
                evidence_id="project-python-version",
                evidence_type=EvidenceType.MEMORY,
                content="This project uses Python 3.11.",
            ),
        ),
    )
    change = ProposedMemoryChange(
        operation="update",
        target_memory_ids=["project-python-version"],
        proposed_content="This project uses Python 3.9.",
    )

    comparison = compare_ai_memory_change(
        request=request,
        change=change,
        provider=LibraryDecisionProvider(),
    )

    assert comparison.baseline.result is not None
    assert comparison.candidate.result is not None
    assert comparison.outcome_changed is True

    # A changed answer alone does not prove which answer is correct.
    report = run_decision_checks(
        request=request,
        result=comparison.candidate.result,
        checks=(),
    )
    assert report.status == "unknown"
