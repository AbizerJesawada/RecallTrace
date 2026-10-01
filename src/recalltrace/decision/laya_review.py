"""Optional, local-only Laya advisory signal for preservation suites."""

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from recalltrace.decision.task_suite import TaskSuiteReport
from recalltrace.decision.task_review import TaskReview


class LayaReviewError(RuntimeError):
    """A local Laya review could not be produced."""


class LayaRunner(Protocol):
    def predict(self, state: str, questions: dict) -> dict: ...


REVIEW_QUESTIONS = {
    "review_priority": {
        "type": "choice",
        "instructions": (
            "How urgently should a person inspect this proposed memory "
            "change? Choose a review priority, not permission to apply it."
        ),
        "criteria": {
            "high": "Evidence suggests a regression or a failed task.",
            "medium": "The result is uncertain or evidence needs checking.",
            "low": "All supplied checks matched and no warning was found.",
        },
    },
}

REVIEW_QUESTIONS_EXPLICIT = {
    "review_priority": {
        "type": "choice",
        "instructions": (
            "Assign a human-review priority from the aggregate test flags. "
            "This is not permission to apply a memory change."
        ),
        "criteria": {
            "high": "introduced_wrong_answer_count or candidate_check_failure_count is positive; a regression needs urgent review.",
            "medium": "No known regression, but an attempt failed, correctness is unknown, or warning_kinds is nonempty.",
            "low": "No regression, failed attempt, unknown correctness, or warning was reported.",
        },
    },
}


@dataclass(frozen=True, slots=True)
class LayaReviewSignal:
    priority: Literal["high", "medium", "low"]
    answer_confidence: float


@dataclass(frozen=True, slots=True)
class LayaReviewAttempt:
    signal: LayaReviewSignal | None
    error: str | None
    succeeded: bool


def effective_review_priority(
    review: TaskReview,
    attempt: LayaReviewAttempt,
) -> Literal["high", "medium", "low"]:
    """Never let an experimental model lower deterministic review urgency."""

    if review.status == "harmful":
        return "high"
    suggested = attempt.signal.priority if attempt.signal is not None else "medium"
    if review.status == "inconclusive" and suggested == "low":
        return "medium"
    return suggested


def build_laya_review_state(suite: TaskSuiteReport) -> str:
    """Send only aggregate test flags; no questions or memory contents."""

    reports = suite.reports
    warning_kinds = sorted({
        warning.kind
        for report in reports
        for audit in (report.baseline_evidence, report.candidate_evidence)
        for warning in audit.warnings
    })
    state = {
        "case_count": len(reports),
        "changed_answer_count": suite.changed_answer_count,
        "failed_attempt_count": suite.failed_attempt_count,
        "introduced_wrong_answer_count": sum(
            report.introduced_wrong_answer is True for report in reports
        ),
        "candidate_check_failure_count": sum(
            report.candidate_checks.status == "failed"
            for report in reports
        ),
        "unknown_correctness_count": sum(
            report.correctness_unknown for report in reports
        ),
        "warning_kinds": warning_kinds,
    }
    return json.dumps(state, sort_keys=True)


class LayaReviewAdvisor:
    """Ask a local Laya checkpoint for advisory human-review priority."""

    def __init__(
        self,
        *,
        runner: LayaRunner | None = None,
        model_path: Path | None = None,
    ) -> None:
        if (runner is None) == (model_path is None):
            raise ValueError("Provide exactly one of runner or model_path.")
        self._runner = runner
        self._model_path = model_path

    def _get_runner(self) -> LayaRunner:
        if self._runner is not None:
            return self._runner
        if self._model_path is None or not self._model_path.is_dir():
            raise LayaReviewError("Local Laya checkpoint was not found.")
        try:
            import laya

            self._runner = laya.load(str(self._model_path))
        except Exception as error:
            raise LayaReviewError(
                "Local Laya checkpoint could not be loaded."
            ) from error
        return self._runner

    def assess(self, suite: TaskSuiteReport) -> LayaReviewSignal:
        return self.assess_state(build_laya_review_state(suite))

    def assess_state(
        self,
        state: str,
        *,
        questions: dict | None = None,
    ) -> LayaReviewSignal:
        """Evaluate synthetic aggregate flags without constructing a task suite."""

        try:
            result = self._get_runner().predict(
                state, REVIEW_QUESTIONS if questions is None else questions
            )
        except LayaReviewError:
            raise
        except Exception as error:
            raise LayaReviewError("Local Laya review failed.") from error

        try:
            answer = result["answers"]["review_priority"]
            priority = answer["choice"]
            confidence = answer["answer_confidence"]
        except (KeyError, TypeError) as error:
            raise LayaReviewError("Laya returned an invalid review.") from error

        if not isinstance(priority, str) or priority not in {
            "high", "medium", "low"
        }:
            raise LayaReviewError("Laya returned an invalid review.")
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not math.isfinite(confidence)
            or not 0 <= confidence <= 1
        ):
            raise LayaReviewError("Laya returned an invalid review.")

        return LayaReviewSignal(priority, float(confidence))


def try_laya_review(
    suite: TaskSuiteReport,
    advisor: LayaReviewAdvisor | None,
) -> LayaReviewAttempt:
    """Keep the deterministic suite report even if Laya is unavailable."""

    if advisor is None:
        return LayaReviewAttempt(
            None, "Local Laya review is not configured.", False
        )
    try:
        signal = advisor.assess(suite)
    except LayaReviewError as error:
        return LayaReviewAttempt(None, str(error), False)
    except Exception:
        return LayaReviewAttempt(None, "Local Laya review failed.", False)
    return LayaReviewAttempt(signal, None, True)
