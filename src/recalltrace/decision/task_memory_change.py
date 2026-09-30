from dataclasses import dataclass, replace
from typing import Literal

from recalltrace.decision.task_models import TaskRequest


class InvalidTaskMemoryChangeError(ValueError):
    """A proposed task-memory change cannot be previewed."""


@dataclass(frozen=True, slots=True)
class TaskMemoryChange:
    operation: Literal["update", "summarize", "delete"]
    target_evidence_id: str
    proposed_content: str | None = None

    def __post_init__(self) -> None:
        if self.operation not in {"update", "summarize", "delete"}:
            raise InvalidTaskMemoryChangeError("Invalid memory operation.")
        if not self.target_evidence_id.strip():
            raise InvalidTaskMemoryChangeError(
                "target_evidence_id cannot be empty"
            )
        if self.operation == "delete":
            if self.proposed_content is not None:
                raise InvalidTaskMemoryChangeError(
                    "Deletion cannot have proposed content."
                )
        elif not (self.proposed_content or "").strip():
            raise InvalidTaskMemoryChangeError(
                "Replacement content cannot be empty."
            )


def preview_task_memory_change(
    *,
    request: TaskRequest,
    change: TaskMemoryChange,
) -> TaskRequest:
    """Return a changed copy; never mutate the original evidence."""

    target = next(
        (
            item
            for item in request.evidence
            if item.evidence_id == change.target_evidence_id
        ),
        None,
    )
    if target is None or target.kind != "memory":
        raise InvalidTaskMemoryChangeError(
            "The target must be a visible memory item."
        )

    if change.operation == "delete":
        evidence = tuple(
            item
            for item in request.evidence
            if item.evidence_id != change.target_evidence_id
        )
    else:
        content = (change.proposed_content or "").strip()
        evidence = tuple(
            replace(
                item,
                content=content,
                source_id=None,
                version=None,
                proposed=True,
            )
            if item.evidence_id == change.target_evidence_id
            else item
            for item in request.evidence
        )

    return replace(request, evidence=evidence)
