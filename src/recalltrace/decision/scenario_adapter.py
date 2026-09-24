from recalltrace.decision.models import (
    DecisionEvidence,
    DecisionRequest,
    EvidenceType,
)
from recalltrace.scenarios.models import ScenarioView


def build_decision_request(
    scenario: ScenarioView,
) -> DecisionRequest:
    """Collect the facts visible in a scenario."""

    order = scenario.order

    evidence = [
        DecisionEvidence(
            evidence_id="order-item-type",
            evidence_type=EvidenceType.ORDER_FACT,
            content=order.item_category,
        ),
        DecisionEvidence(
            evidence_id="order-placed-at",
            evidence_type=EvidenceType.ORDER_FACT,
            content=order.placed_at.isoformat(),
        ),
        DecisionEvidence(
            evidence_id="return-requested-at",
            evidence_type=EvidenceType.ORDER_FACT,
            content=order.return_requested_at.isoformat(),
        ),
    ]

    if order.defective is not None:
        evidence.append(
            DecisionEvidence(
                evidence_id="order-condition",
                evidence_type=EvidenceType.ORDER_FACT,
                content=(
                    "damaged" if order.defective
                    else "undamaged"
                ),
            )
        )

    if order.delivered_at is not None:
        evidence.append(
            DecisionEvidence(
                evidence_id="order-delivered-at",
                evidence_type=EvidenceType.ORDER_FACT,
                content=order.delivered_at.isoformat(),
            )
        )

    for policy in scenario.policies:
        evidence.append(
            DecisionEvidence(
                evidence_id=policy.policy_id,
                evidence_type=EvidenceType.POLICY,
                content=policy.content,
            )
        )

    for memory in scenario.memory:
        evidence.append(
            DecisionEvidence(
                evidence_id=memory.memory_id,
                evidence_type=EvidenceType.MEMORY,
                content=memory.content,
            )
        )

    return DecisionRequest(
        scenario_id=scenario.scenario_id,
        question="Is this return request eligible?",
        evidence=tuple(evidence),
        order=scenario.order,
        policies=tuple(scenario.policies)
    )