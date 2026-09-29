from dataclasses import dataclass
from typing import Literal, Protocol, Sequence

from recalltrace.decision.models import DecisionRequest, DecisionResult


class DecisionCheck(Protocol):
    """Optional, task-supplied check of one decision."""

    def check(
        self,
        request: DecisionRequest,
        result: DecisionResult,
    ) -> tuple[str, ...] | None:
        """Return issues, or None when this check cannot apply."""
        ...


@dataclass(frozen=True, slots=True)
class DecisionCheckReport:
    status: Literal["unknown", "checks_passed", "failed"]
    issues: tuple[str, ...]
    checks_run: int


def run_decision_checks(
    *,
    request: DecisionRequest,
    result: DecisionResult,
    checks: Sequence[DecisionCheck],
) -> DecisionCheckReport:
    """Run available checks without claiming complete correctness."""

    if request.scenario_id != result.scenario_id:
        return DecisionCheckReport(
            status="failed",
            issues=("Decision and request IDs do not match.",),
            checks_run=0,
        )

    issues: list[str] = []
    checks_run = 0
    for check in checks:
        try:
            check_issues = check.check(request, result)
        except Exception:
            issues.append(
                f"{type(check).__name__} could not run."
            )
            continue
        if check_issues is None:
            continue
        checks_run += 1
        issues.extend(check_issues)

    return DecisionCheckReport(
        status=(
            "failed"
            if issues
            else "unknown" if checks_run == 0 else "checks_passed"
        ),
        issues=tuple(issues),
        checks_run=checks_run,
    )
