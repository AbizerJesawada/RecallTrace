from recalltrace.decision.task_checks import run_task_checks
from recalltrace.decision.task_models import (
    TaskEvidence,
    TaskRequest,
    TaskResult,
    TaskStatus,
)


def make_request() -> TaskRequest:
    return TaskRequest(
        task_id="version",
        question="Which version?",
        evidence=(TaskEvidence("version-memory", "Version 2", "memory"),),
    )


def make_result() -> TaskResult:
    return TaskResult(
        task_id="version",
        status=TaskStatus.ANSWERED,
        answer="Version 2",
        reason="Read version memory.",
        used_evidence_ids=("version-memory",),
        missing_information=(),
        provider="fake",
    )


def test_no_applicable_check_is_unknown() -> None:
    class Inapplicable:
        def check(self, request, result):
            return None

    report = run_task_checks(
        request=make_request(),
        result=make_result(),
        checks=(Inapplicable(),),
    )

    assert report.status == "unknown"
    assert report.checks_run == 0


def test_project_check_can_pass_or_fail() -> None:
    class VersionCheck:
        def check(self, request, result):
            return () if result.answer == "Version 2" else ("Wrong version.",)

    passed = run_task_checks(
        request=make_request(),
        result=make_result(),
        checks=(VersionCheck(),),
    )
    failed_result = TaskResult(
        task_id="version",
        status=TaskStatus.ANSWERED,
        answer="Version 3",
        reason="Read version memory.",
        used_evidence_ids=("version-memory",),
        missing_information=(),
        provider="fake",
    )
    failed = run_task_checks(
        request=make_request(),
        result=failed_result,
        checks=(VersionCheck(),),
    )

    assert passed.status == "checks_passed"
    assert passed.checks_run == 1
    assert failed.status == "failed"
    assert failed.issues == ("Wrong version.",)


def test_crashing_check_is_not_reported_as_passed() -> None:
    class CrashingCheck:
        def check(self, request, result):
            raise RuntimeError("broken")

    report = run_task_checks(
        request=make_request(),
        result=make_result(),
        checks=(CrashingCheck(),),
    )

    assert report.status == "failed"
    assert report.checks_run == 0
    assert report.issues == ("CrashingCheck could not run.",)
