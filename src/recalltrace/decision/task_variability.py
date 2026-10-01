"""Repeated, read-only task previews with an unchanged-input control."""

from dataclasses import dataclass

from recalltrace.decision.task_memory_change import (
    TaskMemoryChange,
    preview_task_memory_change,
)
from recalltrace.decision.task_models import TaskRequest, TaskResult
from recalltrace.decision.task_preservation import TaskAttempt, _attempt
from recalltrace.decision.task_provider import TaskProvider


@dataclass(frozen=True, slots=True)
class TaskVariabilityTrial:
    baseline: TaskAttempt
    candidate: TaskAttempt
    no_change_control: TaskAttempt


@dataclass(frozen=True, slots=True)
class TaskVariabilityReport:
    task_id: str
    trials: tuple[TaskVariabilityTrial, ...]
    baseline_varied: bool | None
    candidate_varied: bool | None
    control_varied: bool | None
    consistent_difference: bool | None
    conclusion: str


def _answer_key(result: TaskResult) -> tuple:
    return (result.status, result.answer, result.missing_information)


def _varied(attempts: tuple[TaskAttempt, ...]) -> bool | None:
    if any(attempt.result is None for attempt in attempts):
        return None
    return len({_answer_key(attempt.result) for attempt in attempts}) > 1


def run_task_variability_test(
    *,
    request: TaskRequest,
    change: TaskMemoryChange,
    provider: TaskProvider,
    repetitions: int = 3,
) -> TaskVariabilityReport:
    """Compare paired calls, then repeat the *identical* baseline input.

    A consistent difference is a signal to review, not proof of causation or
    correctness. No candidate is saved or applied.
    """

    if not 2 <= repetitions <= 10:
        raise ValueError("repetitions must be between 2 and 10")
    candidate_request = preview_task_memory_change(request=request, change=change)
    trials = tuple(
        TaskVariabilityTrial(
            baseline=_attempt(request, provider),
            candidate=_attempt(candidate_request, provider),
            no_change_control=_attempt(request, provider),
        )
        for _ in range(repetitions)
    )
    baseline = tuple(trial.baseline for trial in trials)
    candidate = tuple(trial.candidate for trial in trials)
    control = tuple(trial.no_change_control for trial in trials)
    baseline_varied = _varied(baseline)
    candidate_varied = _varied(candidate)
    control_varied = _varied(control)
    if None in (baseline_varied, candidate_varied, control_varied):
        conclusion = "inconclusive_failure"
        consistent_difference = None
    elif baseline_varied or candidate_varied or control_varied or (
        _answer_key(baseline[0].result) != _answer_key(control[0].result)
    ):
        conclusion = "inconclusive_variation"
        consistent_difference = None
    else:
        consistent_difference = (
            _answer_key(baseline[0].result) != _answer_key(candidate[0].result)
        )
        conclusion = (
            "consistent_difference" if consistent_difference
            else "no_observed_change"
        )
    return TaskVariabilityReport(
        task_id=request.task_id,
        trials=trials,
        baseline_varied=baseline_varied,
        candidate_varied=candidate_varied,
        control_varied=control_varied,
        consistent_difference=consistent_difference,
        conclusion=conclusion,
    )
