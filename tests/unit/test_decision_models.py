import pytest

from recalltrace.decision.models import (
    DecisionEvidence,
    DecisionOutcome,
    DecisionResult,
    EvidenceType,
)


def test_evidence_keeps_a_fact_and_its_type() -> None:
    evidence = DecisionEvidence(
        evidence_id="policy-1",
        evidence_type=EvidenceType.POLICY,
        content="Damaged personalized items can be returned.",
    )

    assert evidence.evidence_type == EvidenceType.POLICY
    assert evidence.content == (
        "Damaged personalized items can be returned."
    )


def test_result_records_the_decision_and_used_fact() -> None:
    result = DecisionResult(
        scenario_id="damaged-mug",
        outcome=DecisionOutcome.APPROVE,
        reason="The damaged-item exception applies.",
        used_evidence_ids=("policy-1",),
        missing_information=(),
        confidence=0.9,
        provider="local",
    )

    assert result.outcome == DecisionOutcome.APPROVE
    assert result.used_evidence_ids == ("policy-1",)


def test_confidence_cannot_exceed_one() -> None:
    with pytest.raises(ValueError):
        DecisionResult(
            scenario_id="damaged-mug",
            outcome=DecisionOutcome.APPROVE,
            reason="The exception applies.",
            used_evidence_ids=("policy-1",),
            missing_information=(),
            confidence=1.5,
            provider="local",
        )