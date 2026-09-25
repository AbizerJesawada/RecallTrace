from recalltrace.decision.models import (
    DecisionRequest,
    EvidenceType,
)


def build_memory_decision_input(
    request: DecisionRequest,
) -> str:
    """Prepare the information visible to a memory-based AI."""

    visible_types = {
        EvidenceType.ORDER_FACT,
        EvidenceType.MEMORY,
        EvidenceType.CONTEXT,
    }

    evidence_lines = []

    for item in request.evidence:
        if item.evidence_type not in visible_types:
            continue

        content = item.content

        if item.evidence_id == "order-condition":
            if content == "undamaged":
                content = "not defective (undamaged)"
            elif content == "damaged":
                content = "defective (damaged)"

        evidence_lines.append(
            f"- [{item.evidence_id}] {content}"
        )

    return (
        f"Question: {request.question}\n\n"
        "Available information:\n"
        + "\n".join(evidence_lines)
    )