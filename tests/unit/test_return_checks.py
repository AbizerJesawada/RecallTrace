from recalltrace.decision.checks import run_decision_checks
from recalltrace.decision.models import (
    DecisionOutcome,
    DecisionRequest,
    DecisionResult,
)
from recalltrace.decision.return_checks import ReturnDateCheck
from recalltrace.decision.scenario_adapter import (
    build_decision_request,
)
from recalltrace.scenarios.loader import get_scenario_view


def result_for(request: DecisionRequest, reason: str) -> DecisionResult:
    return DecisionResult(
        scenario_id=request.scenario_id,
        outcome=DecisionOutcome.REJECT,
        reason=reason,
        used_evidence_ids=(),
        missing_information=(),
        confidence=0.8,
        provider="test-provider",
    )


def test_wrong_return_date_claim_fails() -> None:
    request = build_decision_request(
        get_scenario_view("outdated-context")
    )

    report = run_decision_checks(
        request=request,
        result=result_for(request, "48 days after placement."),
        checks=(ReturnDateCheck(),),
    )

    assert report.status == "failed"
    assert "38 days" in report.issues[0]


def test_correct_return_date_claim_passes_this_check() -> None:
    request = build_decision_request(
        get_scenario_view("outdated-context")
    )

    report = run_decision_checks(
        request=request,
        result=result_for(request, "35 days after delivery."),
        checks=(ReturnDateCheck(),),
    )

    assert report.status == "checks_passed"
    assert report.issues == ()


def test_shop_check_is_inapplicable_to_unrelated_question() -> None:
    request = DecisionRequest(
        scenario_id="project-change",
        question="Should we use this library version?",
        evidence=(),
    )

    report = run_decision_checks(
        request=request,
        result=result_for(request, "This version is compatible."),
        checks=(ReturnDateCheck(),),
    )

    assert report.status == "unknown"
    assert report.checks_run == 0


def test_no_auditable_claim_does_not_mean_safe() -> None:
    request = build_decision_request(
        get_scenario_view("outdated-context")
    )

    report = run_decision_checks(
        request=request,
        result=result_for(request, "Policy V2 applies."),
        checks=(ReturnDateCheck(),),
    )

    assert report.status == "unknown"
