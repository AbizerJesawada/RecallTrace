from recalltrace.decision.checks import run_decision_checks
from recalltrace.decision.models import (
    DecisionEvidence,
    DecisionOutcome,
    DecisionRequest,
    DecisionResult,
    EvidenceType,
)


def make_request() -> DecisionRequest:
    return DecisionRequest(
        scenario_id="project-change",
        question="Should we use this library version?",
        evidence=(
            DecisionEvidence(
                evidence_id="project-python-version",
                evidence_type=EvidenceType.MEMORY,
                content="This project uses Python 3.11.",
            ),
        ),
    )


def make_result() -> DecisionResult:
    return DecisionResult(
        scenario_id="project-change",
        outcome=DecisionOutcome.APPROVE,
        reason="The version is compatible.",
        used_evidence_ids=("project-python-version",),
        missing_information=(),
        confidence=0.8,
        provider="test-provider",
    )


def test_no_checks_means_unknown() -> None:
    report = run_decision_checks(
        request=make_request(),
        result=make_result(),
        checks=(),
    )

    assert report.status == "unknown"
    assert report.issues == ()


def test_project_supplied_check_can_flag_an_answer() -> None:
    class CompatibilityCheck:
        def check(self, request, result) -> tuple[str, ...]:
            return ("Compatibility was not verified.",)

    report = run_decision_checks(
        request=make_request(),
        result=make_result(),
        checks=(CompatibilityCheck(),),
    )

    assert report.status == "failed"
    assert report.issues == ("Compatibility was not verified.",)
    assert report.checks_run == 1


def test_inapplicable_check_does_not_claim_success() -> None:
    class ShopOnlyCheck:
        def check(self, request, result) -> None:
            return None

    report = run_decision_checks(
        request=make_request(),
        result=make_result(),
        checks=(ShopOnlyCheck(),),
    )

    assert report.status == "unknown"
    assert report.checks_run == 0


def test_applicable_check_can_pass_without_proving_correctness() -> None:
    class CompatibilityCheck:
        def check(self, request, result) -> tuple[str, ...]:
            return ()

    report = run_decision_checks(
        request=make_request(),
        result=make_result(),
        checks=(CompatibilityCheck(),),
    )

    assert report.status == "checks_passed"
    assert report.issues == ()
    assert report.checks_run == 1


def test_broken_check_cannot_be_reported_as_passed() -> None:
    class BrokenCheck:
        def check(self, request, result) -> tuple[str, ...]:
            raise RuntimeError("private checker details")

    report = run_decision_checks(
        request=make_request(),
        result=make_result(),
        checks=(BrokenCheck(),),
    )

    assert report.status == "failed"
    assert report.issues == ("BrokenCheck could not run.",)


def test_mismatched_request_and_result_are_rejected() -> None:
    result = DecisionResult(
        scenario_id="different-task",
        outcome=DecisionOutcome.APPROVE,
        reason="The version is compatible.",
        used_evidence_ids=(),
        missing_information=(),
        confidence=0.8,
        provider="test-provider",
    )

    report = run_decision_checks(
        request=make_request(),
        result=result,
        checks=(),
    )

    assert report.status == "failed"
    assert report.issues == ("Decision and request IDs do not match.",)
