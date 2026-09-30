from recalltrace.decision.task_memory_change import TaskMemoryChange
from recalltrace.decision.task_models import (
    TaskEvidence,
    TaskRequest,
    TaskResult,
    TaskStatus,
)
from recalltrace.decision.task_preservation import (
    ExpectedTaskAnswer,
    TaskPreservationReport,
    run_task_preservation_test,
)
from recalltrace.decision.task_review import review_task_reports


class FakeProvider:
    def evaluate(self, request: TaskRequest) -> TaskResult:
        return TaskResult(
            task_id=request.task_id,
            status=TaskStatus.ANSWERED,
            answer="Yes",
            reason="Read the visible note.",
            used_evidence_ids=("version",),
            missing_information=(),
            provider="fake",
        )


def make_report(check) -> TaskPreservationReport:
    return run_task_preservation_test(
        request=TaskRequest(
            "setup", "Is setup possible?",
            (TaskEvidence("version", "3.11", "memory"),),
        ),
        change=TaskMemoryChange("update", "version", "3.9"),
        provider=FakeProvider(),
        expected_baseline=ExpectedTaskAnswer(TaskStatus.ANSWERED, "Yes"),
        expected_candidate=ExpectedTaskAnswer(TaskStatus.ANSWERED, "Yes"),
        checks=(check,),
    )


def test_new_project_check_failure_is_harmful() -> None:
    class VersionCheck:
        def check(self, request, result):
            content = request.evidence[0].content
            return () if content == "3.11" else ("Version is too old.",)

    report = make_report(VersionCheck())

    assert report.baseline_checks.status == "checks_passed"
    assert report.candidate_checks.status == "failed"
    assert review_task_reports((report,)).status == "harmful"


def test_check_exception_is_inconclusive_not_harmful() -> None:
    class BrokenCheck:
        def check(self, request, result):
            if request.evidence[0].content == "3.9":
                raise RuntimeError("checker crashed")
            return ()

    report = make_report(BrokenCheck())

    assert report.candidate_checks.errored is True
    assert review_task_reports((report,)).status == "inconclusive"


def test_preexisting_check_failure_is_not_called_new_harm() -> None:
    class AlwaysFail:
        def check(self, request, result):
            return ("Already broken.",)

    report = make_report(AlwaysFail())

    assert review_task_reports((report,)).status == "inconclusive"
