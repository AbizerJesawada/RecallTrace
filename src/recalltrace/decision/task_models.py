from dataclasses import dataclass
from enum import StrEnum
from typing import Literal


class TaskStatus(StrEnum):
    """Whether the agent answered or needs a missing fact."""

    ANSWERED = "answered"
    NEEDS_INFORMATION = "needs_information"


@dataclass(frozen=True, slots=True)
class TaskEvidence:
    evidence_id: str
    content: str
    kind: Literal["fact", "memory", "context"]
    subject: str | None = None
    source_id: str | None = None
    version: int | None = None
    fact_key: str | None = None
    state: Literal["active", "stale"] = "active"
    proposed: bool = False

    def __post_init__(self) -> None:
        if not self.evidence_id.strip():
            raise ValueError("evidence_id cannot be empty")
        if not self.content.strip():
            raise ValueError("evidence content cannot be empty")
        if self.kind not in {"fact", "memory", "context"}:
            raise ValueError("evidence kind is invalid")
        if self.subject is not None and not self.subject.strip():
            raise ValueError("evidence subject cannot be empty")
        if self.source_id is not None and not self.source_id.strip():
            raise ValueError("evidence source_id cannot be empty")
        if self.version is not None and self.version < 1:
            raise ValueError("evidence version must be positive")
        if self.fact_key is not None and not self.fact_key.strip():
            raise ValueError("evidence fact_key cannot be empty")
        if self.state not in {"active", "stale"}:
            raise ValueError("evidence state is invalid")


@dataclass(frozen=True, slots=True)
class TaskRequest:
    task_id: str
    question: str
    evidence: tuple[TaskEvidence, ...]

    def __post_init__(self) -> None:
        if not self.task_id.strip():
            raise ValueError("task_id cannot be empty")
        if not self.question.strip():
            raise ValueError("question cannot be empty")
        ids = [item.evidence_id for item in self.evidence]
        if len(ids) != len(set(ids)):
            raise ValueError("evidence IDs must be unique")


@dataclass(frozen=True, slots=True)
class TaskResult:
    task_id: str
    status: TaskStatus
    answer: str | None
    reason: str
    used_evidence_ids: tuple[str, ...]
    missing_information: tuple[str, ...]
    provider: str

    def __post_init__(self) -> None:
        if not self.task_id.strip():
            raise ValueError("task_id cannot be empty")
        if not self.reason.strip():
            raise ValueError("reason cannot be empty")
        if not self.provider.strip():
            raise ValueError("provider cannot be empty")
        if self.status == TaskStatus.ANSWERED:
            if self.answer is None or not self.answer.strip():
                raise ValueError("answered tasks need an answer")
            if self.missing_information:
                raise ValueError(
                    "answered tasks cannot list missing information"
                )
        elif self.status == TaskStatus.NEEDS_INFORMATION:
            if self.answer is not None:
                raise ValueError(
                    "tasks needing information cannot contain an answer"
                )
            if not self.missing_information:
                raise ValueError(
                    "tasks needing information must name what is missing"
                )
        else:
            raise ValueError("task status is invalid")
