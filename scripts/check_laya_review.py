"""Run the real local Laya advisor on small, labelled demo suites."""

import os
from pathlib import Path
from time import perf_counter

from recalltrace.decision.laya_review import LayaReviewAdvisor, try_laya_review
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
    TaskSuiteReport,
    run_task_preservation_suite,
)


class DemoProvider:
    """Answer a synthetic question using the visible memory value."""

    def evaluate(self, request: TaskRequest) -> TaskResult:
        memory = next(item for item in request.evidence if item.kind == "memory")
        return TaskResult(
            task_id=request.task_id,
            status=TaskStatus.ANSWERED,
            answer=memory.content.removeprefix("Answer: "),
            reason="Read the demo memory value.",
            used_evidence_ids=(memory.evidence_id,),
            missing_information=(),
            provider="demo",
        )


def make_suite(
    *, name: str, candidate: str, labelled: bool
) -> TaskSuiteReport:
    expected = (
        ExpectedTaskAnswer(TaskStatus.ANSWERED, "Yes")
        if labelled
        else None
    )
    return run_task_preservation_suite(
        cases=(
            TaskCase(
                request=TaskRequest(
                    task_id=name,
                    question="What is the demo answer?",
                    evidence=(
                        TaskEvidence("demo-memory", "Answer: Yes", "memory"),
                    ),
                ),
                expected_baseline=expected,
                expected_candidate=expected,
            ),
        ),
        change=TaskMemoryChange(
            "update", "demo-memory", f"Answer: {candidate}"
        ),
        provider=DemoProvider(),
    )


def main() -> int:
    model_dir = os.getenv("RECALLTRACE_LAYA_MODEL_DIR")
    if not model_dir:
        print("Set RECALLTRACE_LAYA_MODEL_DIR to a downloaded local checkpoint.")
        return 1

    os.environ["HF_HUB_OFFLINE"] = "1"
    advisor = LayaReviewAdvisor(model_path=Path(model_dir))
    examples = (
        (
            "wrong-answer",
            make_suite(name="wrong-answer", candidate="No", labelled=True),
            "high",
        ),
        (
            "unknown-correctness",
            make_suite(
                name="unknown-correctness", candidate="No", labelled=False
            ),
            "medium",
        ),
        (
            "no-regression",
            make_suite(name="no-regression", candidate="Yes", labelled=True),
            "low",
        ),
    )
    matched = 0
    for name, suite, expected_priority in examples:
        started = perf_counter()
        attempt = try_laya_review(suite, advisor)
        elapsed = perf_counter() - started
        if not attempt.succeeded or attempt.signal is None:
            print(f"{name}: Laya failed: {attempt.error}")
            return 1
        signal = attempt.signal
        match = signal.priority == expected_priority
        matched += match
        print(
            f"{name}: gate={suite.review.status}, expected={expected_priority}, "
            f"Laya={signal.priority}, confidence={signal.answer_confidence:.3f}, "
            f"match={match}, elapsed={elapsed:.2f}s"
        )

    print(f"Label agreement: {matched}/{len(examples)} small demo cases.")
    print("These examples are a smoke check, not an accuracy or calibration study.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
