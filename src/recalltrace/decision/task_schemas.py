from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from recalltrace.decision.task_models import TaskStatus


class TaskEvidenceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(min_length=1, max_length=100)
    content: str = Field(min_length=1, max_length=20000)
    kind: Literal["fact", "memory", "context"]
    subject: str | None = Field(default=None, max_length=100)
    source_id: str | None = Field(default=None, max_length=255)
    version: int | None = Field(default=None, ge=1)
    state: Literal["active", "stale"] = "active"


class TaskMemoryChangeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation: Literal["update", "summarize", "delete"]
    target_evidence_id: str = Field(min_length=1)
    proposed_content: str | None = Field(default=None, max_length=20000)


class ExpectedTaskAnswerInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TaskStatus
    answer: str | None = None
    missing_information: list[str] | None = None


class TaskPreservationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=1, max_length=100)
    question: str = Field(min_length=1, max_length=2000)
    evidence: list[TaskEvidenceInput] = Field(max_length=50)
    change: TaskMemoryChangeInput
    expected_baseline: ExpectedTaskAnswerInput | None = None
    expected_candidate: ExpectedTaskAnswerInput | None = None


class TaskCaseInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=1, max_length=100)
    question: str = Field(min_length=1, max_length=2000)
    evidence: list[TaskEvidenceInput] = Field(max_length=50)
    expected_baseline: ExpectedTaskAnswerInput | None = None
    expected_candidate: ExpectedTaskAnswerInput | None = None


class TaskSuiteInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    change: TaskMemoryChangeInput
    cases: list[TaskCaseInput] = Field(min_length=1, max_length=20)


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
    errored: bool


class CitedEvidenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    evidence_id: str
    source_id: str | None
    version: int | None
    state: Literal["active", "stale"]
    proposed: bool


class EvidenceWarningResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kind: Literal["stale", "possible_conflict", "unseen_citation"]
    evidence_ids: list[str]
    subject: str | None


class TaskEvidenceAuditResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    cited: list[CitedEvidenceResponse]
    warnings: list[EvidenceWarningResponse]


class TaskPreservationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    task_id: str
    baseline: TaskAttemptResponse
    candidate: TaskAttemptResponse
    baseline_evidence: TaskEvidenceAuditResponse
    candidate_evidence: TaskEvidenceAuditResponse
    baseline_checks: TaskCheckReportResponse
    candidate_checks: TaskCheckReportResponse
    answer_changed: bool | None
    baseline_matches_expected: bool | None
    candidate_matches_expected: bool | None
    introduced_wrong_answer: bool | None
    correctness_unknown: bool


class TaskReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: Literal["harmful", "inconclusive", "ready_for_review"]
    reasons: list[str]


class TaskSuiteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    target_evidence_id: str
    reports: list[TaskPreservationResponse]
    changed_answer_count: int
    failed_attempt_count: int
    review: TaskReviewResponse


class LayaReviewSignalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    priority: Literal["high", "medium", "low"]
    answer_confidence: float = Field(ge=0, le=1)


class LayaReviewAttemptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    signal: LayaReviewSignalResponse | None
    error: str | None
    succeeded: bool


class TaskSuiteLayaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    suite: TaskSuiteResponse
    laya: LayaReviewAttemptResponse
    effective_review_priority: Literal["high", "medium", "low"]
