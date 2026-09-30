from collections.abc import Sequence
from dataclasses import dataclass

from recalltrace.decision.task_checks import TaskCheck
from recalltrace.decision.task_memory_change import (
    TaskMemoryChange,
    preview_task_memory_change,
)
from recalltrace.decision.task_models import TaskRequest
from recalltrace.decision.task_preservation import (
    ExpectedTaskAnswer,
    TaskPreservationReport,
    run_task_preservation_test,
)
from recalltrace.decision.task_provider import TaskProvider
from recalltrace.decision.task_review import TaskReview, review_task_reports


@dataclass(frozen=True, slots=True)
class TaskCase:
    request: TaskRequest
    expected_baseline: ExpectedTaskAnswer | None = None
    expected_candidate: ExpectedTaskAnswer | None = None
    checks: tuple[TaskCheck, ...] = ()


@dataclass(frozen=True, slots=True)
class TaskSuiteReport:
    target_evidence_id: str
    reports: tuple[TaskPreservationReport, ...]
    changed_answer_count: int
    failed_attempt_count: int
    review: TaskReview


def run_task_preservation_suite(
    *,
    cases: Sequence[TaskCase],
    change: TaskMemoryChange,
    provider: TaskProvider,
) -> TaskSuiteReport:
    """Preview one change against multiple independent questions."""

    cases = tuple(cases)
    if not cases:
        raise ValueError("At least one task case is required.")
    task_ids = [case.request.task_id for case in cases]
    if len(task_ids) != len(set(task_ids)):
        raise ValueError("Suite task IDs must be unique.")

    # Reject invalid suites before making any provider call.
    for case in cases:
        preview_task_memory_change(request=case.request, change=change)

    reports = tuple(
        run_task_preservation_test(
            request=case.request,
            change=change,
            provider=provider,
            expected_baseline=case.expected_baseline,
            expected_candidate=case.expected_candidate,
            checks=case.checks,
        )
        for case in cases
    )
    return TaskSuiteReport(
        target_evidence_id=change.target_evidence_id,
        reports=reports,
        changed_answer_count=sum(
            report.answer_changed is True for report in reports
        ),
        failed_attempt_count=sum(
            attempt.result is None
            for report in reports
            for attempt in (report.baseline, report.candidate)
        ),
        review=review_task_reports(reports),
    )
