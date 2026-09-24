from recalltrace.decision.evaluator import RuleBasedReturnEvaluator
from recalltrace.decision.models import (
    DecisionEvidence,
    DecisionOutcome,
    DecisionRequest,
    EvidenceType,
)


def make_request(
    *,
    item_type: str,
    condition: str,
    policy: str | None,
) -> DecisionRequest:
    evidence = [
        DecisionEvidence(
            evidence_id="order-item-type",
            evidence_type=EvidenceType.ORDER_FACT,
            content=item_type,
        ),
        DecisionEvidence(
            evidence_id="order-condition",
            evidence_type=EvidenceType.ORDER_FACT,
            content=condition,
        ),
    ]

    if policy is not None:
        evidence.append(
            DecisionEvidence(
                evidence_id="policy-damaged-personalized",
                evidence_type=EvidenceType.POLICY,
                content=policy,
            )
        )

    return DecisionRequest(
        scenario_id="damaged-mug",
        question="Can the customer return the mug?",
        evidence=tuple(evidence),
    )


def test_approves_when_damage_exception_allows_return() -> None:
    request = make_request(
        item_type="personalized",
        condition="damaged",
        policy="allow",
    )

    result = RuleBasedReturnEvaluator().evaluate(request)

    assert result.outcome == DecisionOutcome.APPROVE
    assert "policy-damaged-personalized" in result.used_evidence_ids


def test_rejects_when_damage_exception_denies_return() -> None:
    request = make_request(
        item_type="personalized",
        condition="damaged",
        policy="deny",
    )

    result = RuleBasedReturnEvaluator().evaluate(request)

    assert result.outcome == DecisionOutcome.REJECT


def test_asks_for_information_when_policy_is_missing() -> None:
    request = make_request(
        item_type="personalized",
        condition="damaged",
        policy=None,
    )

    result = RuleBasedReturnEvaluator().evaluate(request)

    assert result.outcome == DecisionOutcome.REQUEST_MORE_INFORMATION
    assert result.missing_information == (
        "policy-damaged-personalized",
    )

def test_unknown_item_type_does_not_use_standard_policy() -> None:
    request = DecisionRequest(
        scenario_id="unknown-item",
        question="Can this item be returned?",
        evidence=(
            DecisionEvidence(
                evidence_id="order-item-type",
                evidence_type=EvidenceType.ORDER_FACT,
                content="unknown",
            ),
            DecisionEvidence(
                evidence_id="order-condition",
                evidence_type=EvidenceType.ORDER_FACT,
                content="damaged",
            ),
            DecisionEvidence(
                evidence_id="policy-standard",
                evidence_type=EvidenceType.POLICY,
                content="allow",
            ),
        ),
    )

    result = RuleBasedReturnEvaluator().evaluate(request)

    assert result.outcome == DecisionOutcome.REQUEST_MORE_INFORMATION
    assert result.missing_information == ("valid order-item-type",)