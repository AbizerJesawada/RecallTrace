from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from recalltrace.decision.task_preservation import TaskPreservationReport


@dataclass(frozen=True, slots=True)
class TaskReview:
    status: Literal["harmful", "inconclusive", "ready_for_review"]
    reasons: tuple[str, ...]


def review_task_reports(
    reports: Sequence[TaskPreservationReport],
) -> TaskReview:
    """Triage reports; never authorize applying a memory change."""

    if not reports:
        raise ValueError("At least one task report is required.")

    harmful: list[str] = []
    inconclusive: list[str] = []
    for report in reports:
        task_id = report.task_id
        if report.introduced_wrong_answer is True:
            harmful.append(f"{task_id}: candidate introduced a wrong answer.")
        if report.candidate_checks.status == "failed":
            if (
                report.candidate_checks.errored
                or report.baseline_checks.status != "checks_passed"
            ):
                inconclusive.append(
                    f"{task_id}: candidate check failure needs review."
                )
            else:
                harmful.append(
                    f"{task_id}: candidate introduced a project-check failure."
                )

        if report.baseline.result is None or report.candidate.result is None:
            inconclusive.append(f"{task_id}: an AI attempt failed.")
        if report.correctness_unknown:
            inconclusive.append(f"{task_id}: correctness is unknown.")
        if report.baseline_matches_expected is False:
            inconclusive.append(f"{task_id}: baseline did not match its key.")
        if report.candidate_matches_expected is False:
            inconclusive.append(f"{task_id}: candidate did not match its key.")
        if report.baseline_checks.status == "failed":
            inconclusive.append(f"{task_id}: baseline failed a check.")
        if report.baseline_evidence.warnings:
            inconclusive.append(f"{task_id}: baseline evidence needs review.")
        if report.candidate_evidence.warnings:
            inconclusive.append(f"{task_id}: candidate evidence needs review.")

    if harmful:
        return TaskReview("harmful", tuple(harmful + inconclusive))
    if inconclusive:
        return TaskReview("inconclusive", tuple(inconclusive))
    return TaskReview(
        "ready_for_review",
        ("All supplied answer keys matched; human approval is still required.",),
    )
