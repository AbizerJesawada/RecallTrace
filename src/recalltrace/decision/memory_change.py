from dataclasses import replace

from recalltrace.decision.models import (
    DecisionRequest,
    EvidenceType,
)
from recalltrace.scenarios.models import ProposedMemoryChange


class InvalidProposedMemoryChangeError(ValueError):
    """Raised when a proposed change cannot be applied safely."""


def preview_memory_change(
    *,
    request: DecisionRequest,
    change: ProposedMemoryChange,
) -> DecisionRequest:
    """Return a changed copy without changing the original request."""

    if len(change.target_memory_ids) != 1:
        raise InvalidProposedMemoryChangeError(
            "This preview requires exactly one target memory."
        )

    target_id = change.target_memory_ids[0]
    matches = [
        item
        for item in request.evidence
        if item.evidence_id == target_id
    ]

    if (
        len(matches) != 1
        or matches[0].evidence_type != EvidenceType.MEMORY
    ):
        raise InvalidProposedMemoryChangeError(
            "The target memory was not found."
        )

    if change.operation == "delete":
        changed_evidence = tuple(
            item
            for item in request.evidence
            if item.evidence_id != target_id
        )
    else:
        new_content = (change.proposed_content or "").strip()

        if not new_content:
            raise InvalidProposedMemoryChangeError(
                "The proposed memory content cannot be empty."
            )

        changed_evidence = tuple(
            replace(item, content=new_content)
            if item.evidence_id == target_id
            else item
            for item in request.evidence
        )

    return replace(
        request,
        evidence=changed_evidence,
    )