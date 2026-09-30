from dataclasses import dataclass
from typing import Literal

from recalltrace.decision.task_models import (
    TaskEvidence,
    TaskRequest,
    TaskResult,
)


@dataclass(frozen=True, slots=True)
class CitedEvidence:
    """A model citation linked back to caller-supplied metadata."""

    evidence_id: str
    source_id: str | None
    version: int | None
    state: Literal["active", "stale"]
    proposed: bool


@dataclass(frozen=True, slots=True)
class EvidenceWarning:
    kind: Literal["stale", "possible_conflict", "unseen_citation"]
    evidence_ids: tuple[str, ...]
    subject: str | None = None


@dataclass(frozen=True, slots=True)
class TaskEvidenceAudit:
    cited: tuple[CitedEvidence, ...]
    warnings: tuple[EvidenceWarning, ...]


def audit_task_evidence(
    *,
    request: TaskRequest,
    result: TaskResult | None,
) -> TaskEvidenceAudit:
    """Report provenance and possible problems without declaring truth."""

    by_id = {item.evidence_id: item for item in request.evidence}
    cited: list[CitedEvidence] = []
    warnings: list[EvidenceWarning] = []

    if result is not None:
        for evidence_id in dict.fromkeys(result.used_evidence_ids):
            item = by_id.get(evidence_id)
            if item is None:
                warnings.append(
                    EvidenceWarning("unseen_citation", (evidence_id,))
                )
            else:
                cited.append(
                    CitedEvidence(
                        evidence_id=evidence_id,
                        source_id=item.source_id,
                        version=item.version,
                        state=item.state,
                        proposed=item.proposed,
                    )
                )

    for item in request.evidence:
        if item.state == "stale":
            warnings.append(EvidenceWarning("stale", (item.evidence_id,)))

    by_subject: dict[str, list[TaskEvidence]] = {}
    for item in request.evidence:
        if item.subject is not None:
            by_subject.setdefault(item.subject.strip().casefold(), []).append(
                item
            )

    for subject, items in by_subject.items():
        if len({item.content.strip().casefold() for item in items}) > 1:
            warnings.append(
                EvidenceWarning(
                    "possible_conflict",
                    tuple(item.evidence_id for item in items),
                    subject,
                )
            )

    return TaskEvidenceAudit(tuple(cited), tuple(warnings))
