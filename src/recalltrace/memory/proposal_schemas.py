from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from recalltrace.decision.task_models import TaskStatus
from recalltrace.memory.metadata import MemoryMetadata


class ProposalInputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class StoredMemoryReference(ProposalInputModel):
    memory_id: str = Field(min_length=1, max_length=100)
    version: int = Field(ge=1)
    evidence_id: str | None = Field(default=None, min_length=1, max_length=100)
    subject: str | None = Field(default=None, min_length=1, max_length=100)
    visible: bool = True


class ProposalFact(ProposalInputModel):
    """Caller-supplied data, distinct from a store-verified memory version."""

    evidence_id: str = Field(min_length=1, max_length=100)
    content: str = Field(min_length=1, max_length=20000)
    kind: Literal["fact", "context"] = "fact"
    subject: str | None = Field(default=None, min_length=1, max_length=100)


class ProposalAnswerKey(ProposalInputModel):
    status: TaskStatus
    answer: str | None = Field(default=None, min_length=1, max_length=20000)
    missing_information: list[str] | None = None
    author: str = Field(min_length=1, max_length=100)
    source: str = Field(min_length=1, max_length=255)

    @model_validator(mode="after")
    def consistent_key(self) -> "ProposalAnswerKey":
        if self.status == TaskStatus.ANSWERED:
            if self.answer is None or self.missing_information:
                raise ValueError("Answered keys require an answer and no missing facts.")
        elif self.answer is not None:
            raise ValueError("Missing-information keys cannot contain an answer.")
        if self.missing_information is not None and any(
            not value.strip() for value in self.missing_information
        ):
            raise ValueError("Missing fact names cannot be blank.")
        return self


class ProposalTaskCase(ProposalInputModel):
    task_id: str = Field(min_length=1, max_length=100)
    question: str = Field(min_length=1, max_length=20000)
    facts: list[ProposalFact] = Field(default_factory=list, max_length=50)
    memories: list[StoredMemoryReference] = Field(default_factory=list, max_length=50)
    expected_baseline: ProposalAnswerKey | None = None
    expected_candidate: ProposalAnswerKey | None = None


class ProposalChange(ProposalInputModel):
    operation: Literal["add", "update", "summarize", "delete", "retrieve", "filter"]
    memory_id: str = Field(min_length=1, max_length=100)
    expected_version: int | None = Field(default=None, ge=1)
    content: str | None = Field(default=None, min_length=1, max_length=20000)
    memory_type: str | None = Field(default=None, min_length=1, max_length=50)
    source: str = Field(min_length=1, max_length=255)
    metadata: MemoryMetadata | None = None
    summary_sources: list[StoredMemoryReference] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def operation_contract(self) -> "ProposalChange":
        if self.operation == "add":
            if self.expected_version is not None or self.memory_type is None:
                raise ValueError("Add requires a memory type and an unused memory ID.")
        elif self.expected_version is None:
            raise ValueError("This operation requires the expected active version.")
        if self.operation in {"add", "update", "summarize"}:
            if self.content is None:
                raise ValueError("This operation requires proposed content.")
        elif self.content is not None or self.memory_type is not None or self.metadata is not None:
            raise ValueError("This operation cannot replace content or memory type.")
        if self.summary_sources and self.operation != "summarize":
            raise ValueError("Only summarization can have additional source memories.")
        ids = [self.memory_id] + [ref.memory_id for ref in self.summary_sources]
        if len(ids) != len(set(ids)):
            raise ValueError("Summary source memory IDs must be unique.")
        if any(not ref.visible for ref in self.summary_sources):
            raise ValueError("Summary sources must be visible.")
        return self


class ProposalCreate(ProposalInputModel):
    author: str = Field(min_length=1, max_length=100)
    change: ProposalChange
    cases: list[ProposalTaskCase] = Field(min_length=1, max_length=20)


class ProposalDecision(ProposalInputModel):
    reviewer: str = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=1, max_length=1000)
    feedback_category: Literal[
        "correctness", "missing_fact", "source_quality", "privacy", "duplicate",
        "stale_context", "other",
    ] | None = None


class ProposalAuditResponse(BaseModel):
    id: int
    action: str
    actor: str
    reason: str
    version_changes: dict
    created_at: datetime
    feedback_category: str | None = None


class ProposalResponse(BaseModel):
    proposal_id: str
    status: Literal["pending", "approved", "rejected", "rolled_back"]
    operation: str
    author: str
    created_at: datetime
    snapshot: dict
    report: dict
    snapshot_hash: str
    report_hash: str
    applied_versions: dict
    rollback_versions: dict
    audit: list[ProposalAuditResponse]
