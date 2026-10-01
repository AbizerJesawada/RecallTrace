from recalltrace.decision.task_memory_change import TaskMemoryChange
from recalltrace.decision.task_models import (
    TaskEvidence,
    TaskRequest,
    TaskResult,
    TaskStatus,
)
from recalltrace.decision.task_provider import TaskProviderError
from recalltrace.decision.task_variability import run_task_variability_test


REQUEST = TaskRequest(
    "demo", "What is the value?", (TaskEvidence("memory", "old", "memory"),)
)
CHANGE = TaskMemoryChange("update", "memory", "new")


def result(request: TaskRequest, answer: str) -> TaskResult:
    return TaskResult(
        task_id=request.task_id,
        status=TaskStatus.ANSWERED,
        answer=answer,
        reason="Used the visible item.",
        used_evidence_ids=("memory",),
        missing_information=(),
        provider="fake",
    )


class MemoryProvider:
    def __init__(self) -> None:
        self.inputs: list[TaskRequest] = []

    def evaluate(self, request: TaskRequest) -> TaskResult:
        self.inputs.append(request)
        return result(request, request.evidence[0].content)


class FluctuatingProvider:
    def __init__(self) -> None:
        self.calls = 0

    def evaluate(self, request: TaskRequest) -> TaskResult:
        self.calls += 1
        return result(request, "old" if self.calls % 2 else "new")


class FailingProvider:
    def evaluate(self, request: TaskRequest) -> TaskResult:
        raise TaskProviderError("model unavailable")


def test_repeated_difference_has_identical_no_change_control() -> None:
    provider = MemoryProvider()
    report = run_task_variability_test(
        request=REQUEST, change=CHANGE, provider=provider, repetitions=3
    )
    assert report.conclusion == "consistent_difference"
    assert report.consistent_difference is True
    assert report.control_varied is False
    assert len(provider.inputs) == 9
    assert provider.inputs[0] == provider.inputs[2] == REQUEST
    assert provider.inputs[1].evidence[0].content == "new"
    assert REQUEST.evidence[0].content == "old"


def test_no_change_control_exposes_model_variation() -> None:
    report = run_task_variability_test(
        request=REQUEST, change=CHANGE, provider=FluctuatingProvider(),
        repetitions=3,
    )
    assert report.conclusion == "inconclusive_variation"
    assert report.consistent_difference is None
    assert report.control_varied is True


def test_failed_calls_are_not_reported_as_memory_effect() -> None:
    report = run_task_variability_test(
        request=REQUEST, change=CHANGE, provider=FailingProvider(),
        repetitions=2,
    )
    assert report.conclusion == "inconclusive_failure"
    assert report.consistent_difference is None
    assert report.trials[0].baseline.error == "model unavailable"


def test_repetition_count_is_bounded() -> None:
    try:
        run_task_variability_test(
            request=REQUEST, change=CHANGE, provider=MemoryProvider(),
            repetitions=11,
        )
    except ValueError as error:
        assert "between 2 and 10" in str(error)
    else:
        raise AssertionError("unbounded provider calls were allowed")
