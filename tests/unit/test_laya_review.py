from pathlib import Path

import pytest

from recalltrace.decision.laya_review import (
    LayaReviewAdvisor,
    LayaReviewError,
    LayaReviewAttempt,
    LayaReviewSignal,
    build_laya_review_state,
    effective_review_priority,
    try_laya_review,
)
from recalltrace.decision.task_review import TaskReview
from recalltrace.decision.task_memory_change import TaskMemoryChange
from recalltrace.decision.task_models import (
    TaskEvidence,
    TaskRequest,
    TaskResult,
    TaskStatus,
)
from recalltrace.decision.task_preservation import ExpectedTaskAnswer
from recalltrace.decision.task_suite import (
    TaskCase,
    run_task_preservation_suite,
)


class FakeTaskProvider:
    def evaluate(self, request: TaskRequest) -> TaskResult:
        return TaskResult(
            task_id=request.task_id,
            status=TaskStatus.ANSWERED,
            answer="Yes",
            reason="Used the visible memory.",
            used_evidence_ids=("private-memory",),
            missing_information=(),
            provider="fake",
        )


def make_suite():
    return run_task_preservation_suite(
        cases=(
            TaskCase(
                request=TaskRequest(
                    "private-task",
                    "Does secret customer information say yes?",
                    (
                        TaskEvidence(
                            "private-memory",
                            "SECRET customer memory says yes",
                            "memory",
                        ),
                    ),
                ),
                expected_baseline=ExpectedTaskAnswer(
                    TaskStatus.ANSWERED, "Yes"
                ),
                expected_candidate=ExpectedTaskAnswer(
                    TaskStatus.ANSWERED, "Yes"
                ),
            ),
        ),
        change=TaskMemoryChange(
            "update", "private-memory", "SECRET replacement"
        ),
        provider=FakeTaskProvider(),
    )


class FakeLayaRunner:
    def __init__(self, answer=None) -> None:
        self.answer = answer or {
            "answers": {
                "review_priority": {
                    "choice": "high",
                    "answer_confidence": 0.78,
                }
            }
        }
        self.state = None
        self.questions = None

    def predict(self, state, questions):
        self.state = state
        self.questions = questions
        return self.answer


def test_local_laya_signal_is_advisory_and_content_free() -> None:
    suite = make_suite()
    runner = FakeLayaRunner()

    signal = LayaReviewAdvisor(runner=runner).assess(suite)

    assert signal.priority == "high"
    assert signal.answer_confidence == 0.78
    assert suite.review.status == "ready_for_review"
    assert "SECRET" not in runner.state
    assert "private-task" not in runner.state
    assert "review_priority" in runner.questions
    assert build_laya_review_state(suite) == runner.state


@pytest.mark.parametrize(
    "answer",
    [
        {"answers": {"review_priority": {"choice": "apply", "answer_confidence": 0.9}}},
        {"answers": {"review_priority": {"choice": "low", "answer_confidence": 2}}},
        {"answers": {"review_priority": {"choice": "low"}}},
    ],
)
def test_invalid_laya_result_is_rejected(answer: dict) -> None:
    with pytest.raises(LayaReviewError, match="invalid"):
        LayaReviewAdvisor(runner=FakeLayaRunner(answer)).assess(make_suite())


def test_missing_local_checkpoint_does_not_break_suite(tmp_path: Path) -> None:
    suite = make_suite()
    advisor = LayaReviewAdvisor(model_path=tmp_path / "missing")

    attempt = try_laya_review(suite, advisor)

    assert attempt.succeeded is False
    assert attempt.signal is None
    assert "checkpoint was not found" in attempt.error
    assert suite.review.status == "ready_for_review"


def test_unconfigured_laya_is_explicitly_unavailable() -> None:
    attempt = try_laya_review(make_suite(), None)

    assert attempt.succeeded is False
    assert attempt.error == "Local Laya review is not configured."


@pytest.mark.parametrize(
    ("gate", "suggestion", "effective"),
    [
        ("harmful", "low", "high"),
        ("inconclusive", "low", "medium"),
        ("inconclusive", "high", "high"),
        ("ready_for_review", "low", "low"),
    ],
)
def test_deterministic_priority_floor(gate, suggestion, effective) -> None:
    attempt = LayaReviewAttempt(LayaReviewSignal(suggestion, 0.99), None, True)
    assert effective_review_priority(TaskReview(gate, ()), attempt) == effective


def test_unavailable_laya_never_reduces_harmful_priority() -> None:
    unavailable = LayaReviewAttempt(None, "not configured", False)
    assert effective_review_priority(TaskReview("harmful", ()), unavailable) == "high"
    assert effective_review_priority(TaskReview("ready_for_review", ()), unavailable) == "medium"
