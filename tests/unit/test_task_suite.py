import pytest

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


class FakeProvider:
    def __init__(self) -> None:
        self.requests: list[TaskRequest] = []

    def evaluate(self, request: TaskRequest) -> TaskResult:
        self.requests.append(request)
        version = next(
            item.content for item in request.evidence
            if item.evidence_id == "python-version"
        )
        return TaskResult(
            task_id=request.task_id,
            status=TaskStatus.ANSWERED,
            answer="Yes" if version == "Python 3.11" else "No",
            reason="Read the visible project version.",
            used_evidence_ids=("python-version",),
            missing_information=(),
            provider="fake",
        )


def make_case(task_id: str, *, stale: bool = False) -> TaskCase:
    request = TaskRequest(
        task_id=task_id,
        question=f"Is Python 3.11 suitable for {task_id}?",
        evidence=(
            TaskEvidence(
                "python-version", "Python 3.11", "memory",
                subject="python-version", source_id="pyproject.toml",
                version=2, state="stale" if stale else "active",
            ),
        ),
    )
    return TaskCase(
        request=request,
        expected_baseline=ExpectedTaskAnswer(TaskStatus.ANSWERED, "Yes"),
        expected_candidate=ExpectedTaskAnswer(TaskStatus.ANSWERED, "No"),
    )


def change() -> TaskMemoryChange:
    return TaskMemoryChange("update", "python-version", "Python 3.9")


def test_suite_runs_same_preview_across_two_questions() -> None:
    provider = FakeProvider()
    cases = (make_case("library-upgrade"), make_case("setup-guide"))

    suite = run_task_preservation_suite(
        cases=cases, change=change(), provider=provider
    )

    assert len(suite.reports) == 2
    assert suite.changed_answer_count == 2
    assert suite.failed_attempt_count == 0
    assert suite.review.status == "ready_for_review"
    assert [item.evidence[0].content for item in provider.requests] == [
        "Python 3.11", "Python 3.9", "Python 3.11", "Python 3.9"
    ]
    assert cases[0].request.evidence[0].content == "Python 3.11"
    assert suite.reports[0].baseline_evidence.cited[0].source_id == (
        "pyproject.toml"
    )
    candidate_citation = suite.reports[0].candidate_evidence.cited[0]
    assert candidate_citation.proposed is True
    assert candidate_citation.source_id is None
    assert candidate_citation.version is None


def test_known_regression_is_harmful() -> None:
    case = make_case("setup-guide")
    case = TaskCase(
        request=case.request,
        expected_baseline=case.expected_baseline,
        expected_candidate=ExpectedTaskAnswer(TaskStatus.ANSWERED, "Yes"),
    )

    suite = run_task_preservation_suite(
        cases=(case,), change=change(), provider=FakeProvider()
    )

    assert suite.review.status == "harmful"
    assert suite.reports[0].introduced_wrong_answer is True


def test_missing_answer_key_is_inconclusive() -> None:
    case = TaskCase(request=make_case("setup-guide").request)

    suite = run_task_preservation_suite(
        cases=(case,), change=change(), provider=FakeProvider()
    )

    assert suite.review.status == "inconclusive"


def test_stale_evidence_requires_review_even_with_matching_keys() -> None:
    suite = run_task_preservation_suite(
        cases=(make_case("setup-guide", stale=True),),
        change=change(), provider=FakeProvider(),
    )

    assert suite.review.status == "inconclusive"


def test_invalid_case_blocks_all_provider_calls() -> None:
    valid = make_case("library-upgrade")
    invalid = TaskCase(
        request=TaskRequest(
            "setup-guide", "What version?",
            (TaskEvidence("other", "No version", "memory"),),
        )
    )
    provider = FakeProvider()

    with pytest.raises(ValueError, match="visible memory"):
        run_task_preservation_suite(
            cases=(valid, invalid), change=change(), provider=provider
        )

    assert provider.requests == []


def test_duplicate_task_id_is_rejected() -> None:
    with pytest.raises(ValueError, match="unique"):
        run_task_preservation_suite(
            cases=(make_case("same"), make_case("same")),
            change=change(), provider=FakeProvider(),
        )
