from recalltrace.decision.task_memory_change import TaskMemoryChange
from recalltrace.decision.task_models import (
    TaskEvidence,
    TaskRequest,
    TaskResult,
    TaskStatus,
)
from recalltrace.decision.task_preservation import (
    ExpectedTaskAnswer,
    run_task_preservation_test,
)
from recalltrace.decision.task_provider import TaskProviderError


def make_request() -> TaskRequest:
    return TaskRequest(
        task_id="library-upgrade",
        question="Can this project use NovaLib 5?",
        evidence=(
            TaskEvidence("python-version", "Python 3.11", "memory"),
            TaskEvidence(
                "library-rule", "NovaLib 5 requires Python 3.11", "fact"
            ),
        ),
    )


class FakeProvider:
    def __init__(self, fail_on_old: bool = False) -> None:
        self.requests = []
        self.fail_on_old = fail_on_old

    def evaluate(self, request: TaskRequest) -> TaskResult:
        self.requests.append(request)
        version = next(
            item.content
            for item in request.evidence
            if item.evidence_id == "python-version"
        )
        if self.fail_on_old and version == "Python 3.11":
            raise TaskProviderError("Model answer was invalid.")
        answer = "Yes" if version == "Python 3.11" else "No"
        return TaskResult(
            task_id=request.task_id,
            status=TaskStatus.ANSWERED,
            answer=answer,
            reason="Compared visible version with the library rule.",
            used_evidence_ids=("python-version", "library-rule"),
            missing_information=(),
            provider="fake",
        )


def make_change() -> TaskMemoryChange:
    return TaskMemoryChange("update", "python-version", "Python 3.9")


def test_non_shop_task_compares_expected_answers_without_leaking_key() -> None:
    request = make_request()
    provider = FakeProvider()
    report = run_task_preservation_test(
        request=request,
        change=make_change(),
        provider=provider,
        expected_baseline=ExpectedTaskAnswer(TaskStatus.ANSWERED, "Yes"),
        expected_candidate=ExpectedTaskAnswer(TaskStatus.ANSWERED, "No"),
    )

    assert report.answer_changed is True
    assert report.baseline_matches_expected is True
    assert report.candidate_matches_expected is True
    assert report.introduced_wrong_answer is False
    assert report.correctness_unknown is False
    assert report.baseline_checks.status == "unknown"
    assert request.evidence[0].content == "Python 3.11"
    assert provider.requests[0] == request
    assert provider.requests[1].evidence[0].content == "Python 3.9"
    assert all(
        not hasattr(item, "expected_candidate")
        for item in provider.requests
    )


def test_changed_answer_without_answer_key_is_unknown() -> None:
    report = run_task_preservation_test(
        request=make_request(),
        change=make_change(),
        provider=FakeProvider(),
    )

    assert report.answer_changed is True
    assert report.baseline_matches_expected is None
    assert report.candidate_matches_expected is None
    assert report.introduced_wrong_answer is None
    assert report.correctness_unknown is True


def test_wrong_candidate_is_reported_as_regression() -> None:
    report = run_task_preservation_test(
        request=make_request(),
        change=make_change(),
        provider=FakeProvider(),
        expected_baseline=ExpectedTaskAnswer(TaskStatus.ANSWERED, "Yes"),
        expected_candidate=ExpectedTaskAnswer(TaskStatus.ANSWERED, "Yes"),
    )

    assert report.introduced_wrong_answer is True
    assert report.candidate_matches_expected is False


def test_second_attempt_runs_when_first_provider_answer_fails() -> None:
    provider = FakeProvider(fail_on_old=True)
    report = run_task_preservation_test(
        request=make_request(),
        change=make_change(),
        provider=provider,
        expected_baseline=ExpectedTaskAnswer(TaskStatus.ANSWERED, "Yes"),
        expected_candidate=ExpectedTaskAnswer(TaskStatus.ANSWERED, "No"),
    )

    assert len(provider.requests) == 2
    assert report.baseline.result is None
    assert report.candidate.result is not None
    assert report.answer_changed is None
    assert report.correctness_unknown is True


def test_project_check_can_flag_candidate_answer() -> None:
    class PythonVersionCheck:
        def check(self, request, result) -> tuple[str, ...]:
            version = next(
                item.content
                for item in request.evidence
                if item.evidence_id == "python-version"
            )
            if version == "Python 3.9" and result.answer == "No":
                return ("Project requires manual compatibility review.",)
            return ()

    report = run_task_preservation_test(
        request=make_request(),
        change=make_change(),
        provider=FakeProvider(),
        checks=(PythonVersionCheck(),),
    )

    assert report.baseline_checks.status == "checks_passed"
    assert report.candidate_checks.status == "failed"
    assert report.correctness_unknown is True
