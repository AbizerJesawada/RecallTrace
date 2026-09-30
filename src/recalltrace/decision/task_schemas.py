from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from recalltrace.decision.task_models import TaskStatus


class TaskEvidenceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(min_length=1)
    content: str = Field(min_length=1)
    kind: Literal["fact", "memory", "context"]


class TaskMemoryChangeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation: Literal["update", "summarize", "delete"]
    target_evidence_id: str = Field(min_length=1)
    proposed_content: str | None = None


class ExpectedTaskAnswerInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TaskStatus
    answer: str | None = None
    missing_information: list[str] | None = None


class TaskPreservationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=1)
    question: str = Field(min_length=1)
    evidence: list[TaskEvidenceInput]
    change: TaskMemoryChangeInput
    expected_baseline: ExpectedTaskAnswerInput | None = None
    expected_candidate: ExpectedTaskAnswerInput | None = None


class TaskResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    task_id: str
    status: TaskStatus
    answer: str | None
    reason: str
    used_evidence_ids: list[str]
    missing_information: list[str]
    provider: str


class TaskAttemptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    result: TaskResultResponse | None
    error: str | None


class TaskCheckReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: Literal["unknown", "checks_passed", "failed"]
    issues: list[str]
    checks_run: int


class TaskPreservationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    task_id: str
    baseline: TaskAttemptResponse
    candidate: TaskAttemptResponse
    baseline_checks: TaskCheckReportResponse
    candidate_checks: TaskCheckReportResponse
    answer_changed: bool | None
    baseline_matches_expected: bool | None
    candidate_matches_expected: bool | None
    introduced_wrong_answer: bool | None
    correctness_unknown: bool
