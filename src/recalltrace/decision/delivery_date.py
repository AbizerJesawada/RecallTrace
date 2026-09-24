import re
from dataclasses import dataclass
from datetime import date

from recalltrace.decision.models import (
    DecisionRequest,
    EvidenceType,
)


@dataclass(frozen=True, slots=True)
class DeliveryDateEvidence:
    delivered_at: date
    evidence_id: str


def find_delivery_date(
    request: DecisionRequest,
) -> DeliveryDateEvidence | None:
    """Find the delivery date in the order or its memory."""

    order = request.order

    if order is None:
        return None

    if order.delivered_at is not None:
        return DeliveryDateEvidence(
            delivered_at=order.delivered_at,
            evidence_id="order-delivered-at",
        )

    pattern = re.compile(
        rf"{re.escape(order.order_id)} was delivered on "
        r"(\d{4}-\d{2}-\d{2})\.",
        re.IGNORECASE,
    )

    for item in request.evidence:
        if item.evidence_type != EvidenceType.MEMORY:
            continue

        match = pattern.fullmatch(item.content.strip())

        if match is None:
            continue

        try:
            delivered_at = date.fromisoformat(match.group(1))
        except ValueError:
            continue

        return DeliveryDateEvidence(
            delivered_at=delivered_at,
            evidence_id=item.evidence_id,
        )

    return None