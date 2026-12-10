"""Explicit human confirmation, never an automatically trusted model answer."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from recalltrace.memory.proposal_schemas import (
    ProposalAnswerKey,
    ProposalInputModel,
    ProposalTaskCase,
)


class RegressionCapture(ProposalInputModel):
    task_id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=100)
    reviewer: str = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=1, max_length=1000)
    expected: ProposalAnswerKey
    confirmed: Literal[True]

    @model_validator(mode="after")
    def reviewer_owns_key(self) -> "RegressionCapture":
        if self.expected.author != self.reviewer:
            raise ValueError("The expected answer author must be the confirming reviewer.")
        return self


class RegressionResponse(BaseModel):
    regression_id: str
    name: str
    source_proposal_id: str
    source_task_id: str
    source_snapshot_hash: str
    source_report_hash: str
    reviewer: str
    confirmed_principal: str
    memory_subjects: dict[str, str | None]
    reason: str
    case: ProposalTaskCase
    case_hash: str
    created_at: datetime
    status: Literal["active", "retired"] = "active"
    revision: int = Field(default=1, ge=1)
    lifecycle_hash: str


class RegressionRetire(ProposalInputModel):
    expected_revision: int = Field(ge=1)
    expected_case_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    reviewer: str = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=1, max_length=1000)
    confirmed: Literal[True]


class RegressionReconfirm(RegressionRetire):
    expected_dependencies_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    expected: ProposalAnswerKey

    @model_validator(mode="after")
    def reviewer_owns_key(self) -> "RegressionReconfirm":
        if self.expected.author != self.reviewer:
            raise ValueError("The expected answer author must be the confirming reviewer.")
        return self


class RegressionHistoryEntry(BaseModel):
    revision: int
    action: Literal["captured", "retired", "reconfirmed"]
    status: Literal["active", "retired"]
    reviewer: str
    reason: str
    confirmed_principal: str
    created_at: datetime
    case_hash: str
    lifecycle_hash: str
    case: ProposalTaskCase
    memory_subjects: dict[str, str | None]
    dependency_snapshots: dict[str, dict | None] | None = None


class RegressionDetail(BaseModel):
    test: RegressionResponse
    history: list[RegressionHistoryEntry]
    current_memories: dict[str, dict | None]
    dependencies_hash: str
