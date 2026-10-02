from collections.abc import Sequence
from dataclasses import dataclass

from recalltrace.decision.task_checks import (
    TaskCheck,
    TaskCheckReport,
    run_task_checks,
)
from recalltrace.decision.task_evidence_audit import (
    TaskEvidenceAudit,
    audit_task_evidence,
)
from recalltrace.decision.task_memory_change import (
    TaskMemoryChange,
    preview_task_memory_change,
)
from recalltrace.decision.task_models import (
    TaskRequest,
    TaskResult,
    TaskStatus,
)
from recalltrace.decision.task_provider import (
    TaskProvider,
    TaskProviderError,
)


@dataclass(frozen=True, slots=True)
class ExpectedTaskAnswer:
    """An optional, private exact-answer key for one task attempt."""

    status: TaskStatus
    answer: str | None
    missing_information: tuple[str, ...] | None = None

    def __post_init__(self) -> None:
        if self.status == TaskStatus.ANSWERED:
            if self.answer is None or not self.answer.strip():
                raise ValueError("Expected answered task needs an answer")
        elif self.status == TaskStatus.NEEDS_INFORMATION:
            if self.answer is not None:
                raise ValueError(
                    "Expected missing-information task cannot have an answer"
                )
        else:
            raise ValueError("Expected task status is invalid")


@dataclass(frozen=True, slots=True)
class TaskAttempt:
    result: TaskResult | None
    error: str | None


@dataclass(frozen=True, slots=True)
class TaskPreservationReport:
    task_id: str
    baseline: TaskAttempt
    candidate: TaskAttempt
    baseline_evidence: TaskEvidenceAudit
    candidate_evidence: TaskEvidenceAudit
    baseline_checks: TaskCheckReport
    candidate_checks: TaskCheckReport
    answer_changed: bool | None
    baseline_matches_expected: bool | None
    candidate_matches_expected: bool | None
    introduced_wrong_answer: bool | None
    correctness_unknown: bool


def _attempt(
    request: TaskRequest,
    provider: TaskProvider,
) -> TaskAttempt:
    try:
        result = provider.evaluate(request)
    except TaskProviderError as error:
        return TaskAttempt(result=None, error=str(error))

    if result.task_id != request.task_id:
        return TaskAttempt(
            result=None,
            error="Provider returned an answer for another task.",
        )
    return TaskAttempt(result=result, error=None)


def _matches_expected(
    attempt: TaskAttempt,
    expected: ExpectedTaskAnswer | None,
) -> bool | None:
    if attempt.result is None or expected is None:
        return None
    result = attempt.result
    if result.status != expected.status:
        return False
    if result.answer != expected.answer:
        return False
    if expected.missing_information is not None:
        return set(result.missing_information) == set(
            expected.missing_information
        )
    return True


def run_task_preservation_test(
    *,
    request: TaskRequest,
    change: TaskMemoryChange,
    provider: TaskProvider,
    expected_baseline: ExpectedTaskAnswer | None = None,
    expected_candidate: ExpectedTaskAnswer | None = None,
    checks: Sequence[TaskCheck] = (),
) -> TaskPreservationReport:
    """Preview a memory change and compare independent task attempts."""

    candidate_request = preview_task_memory_change(
        request=request,
        change=change,
    )

    # Expected answers and checkers are never given to the provider.
    baseline = _attempt(request, provider)
    candidate = _attempt(candidate_request, provider)

    return compare_task_attempts(
        request=request,
        candidate_request=candidate_request,
        baseline=baseline,
        candidate=candidate,
        expected_baseline=expected_baseline,
        expected_candidate=expected_candidate,
        checks=checks,
    )


def compare_task_attempts(
    *,
    request: TaskRequest,
    candidate_request: TaskRequest,
    baseline: TaskAttempt,
    candidate: TaskAttempt,
    expected_baseline: ExpectedTaskAnswer | None = None,
    expected_candidate: ExpectedTaskAnswer | None = None,
    checks: Sequence[TaskCheck] = (),
) -> TaskPreservationReport:
    """Compare evaluated snapshots, including add/retrieve/filter previews."""

    if request.task_id != candidate_request.task_id:
        raise ValueError("Before and after requests must have the same task ID.")

    def check_attempt(
        task_request: TaskRequest,
        attempt: TaskAttempt,
    ) -> TaskCheckReport:
        if attempt.result is None:
            return TaskCheckReport("unknown", (), 0)
        return run_task_checks(
            request=task_request,
            result=attempt.result,
            checks=checks,
        )

    baseline_checks = check_attempt(request, baseline)
    candidate_checks = check_attempt(candidate_request, candidate)
    baseline_matches = _matches_expected(baseline, expected_baseline)
    candidate_matches = _matches_expected(candidate, expected_candidate)

    if baseline.result is None or candidate.result is None:
        answer_changed = None
    else:
        answer_changed = (
            baseline.result.status,
            baseline.result.answer,
            baseline.result.missing_information,
        ) != (
            candidate.result.status,
            candidate.result.answer,
            candidate.result.missing_information,
        )

    introduced_wrong = (
        None
        if baseline_matches is None or candidate_matches is None
        else baseline_matches and not candidate_matches
    )

    return TaskPreservationReport(
        task_id=request.task_id,
        baseline=baseline,
        candidate=candidate,
        baseline_evidence=audit_task_evidence(
            request=request,
            result=baseline.result,
        ),
        candidate_evidence=audit_task_evidence(
            request=candidate_request,
            result=candidate.result,
        ),
        baseline_checks=baseline_checks,
        candidate_checks=candidate_checks,
        answer_changed=answer_changed,
        baseline_matches_expected=baseline_matches,
        candidate_matches_expected=candidate_matches,
        introduced_wrong_answer=introduced_wrong,
        correctness_unknown=(
            baseline_matches is None or candidate_matches is None
        ),
    )
