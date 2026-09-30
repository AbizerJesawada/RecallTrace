from dataclasses import dataclass
from typing import Literal, Protocol, Sequence

from recalltrace.decision.task_models import TaskRequest, TaskResult


class TaskCheck(Protocol):
    """A project-supplied check for an open-text task answer."""

    def check(
        self,
        request: TaskRequest,
        result: TaskResult,
    ) -> tuple[str, ...] | None: ...


@dataclass(frozen=True, slots=True)
class TaskCheckReport:
    status: Literal["unknown", "checks_passed", "failed"]
    issues: tuple[str, ...]
    checks_run: int
    errored: bool = False


def run_task_checks(
    *,
    request: TaskRequest,
    result: TaskResult,
    checks: Sequence[TaskCheck],
) -> TaskCheckReport:
    if request.task_id != result.task_id:
        return TaskCheckReport(
            status="failed",
            issues=("Task and answer IDs do not match.",),
            checks_run=0,
        )

    issues: list[str] = []
    checks_run = 0
    errored = False
    for check in checks:
        try:
            check_issues = check.check(request, result)
        except Exception:
            issues.append(f"{type(check).__name__} could not run.")
            errored = True
            continue
        if check_issues is None:
            continue
        checks_run += 1
        issues.extend(check_issues)

    return TaskCheckReport(
        status=(
            "failed"
            if issues
            else "unknown" if checks_run == 0 else "checks_passed"
        ),
        issues=tuple(issues),
        checks_run=checks_run,
        errored=errored,
    )
