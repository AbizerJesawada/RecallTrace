from recalltrace.decision.reason_audit import audit_date_claims
from recalltrace.decision.scenario_adapter import build_decision_request
from recalltrace.scenarios.loader import get_scenario_view


def test_flags_wrong_number_of_days_after_placement() -> None:
    request = build_decision_request(
        get_scenario_view("outdated-context")
    )

    issues = audit_date_claims(
        request,
        "The request was 48 days after placement.",
    )

    assert len(issues) == 1
    assert "38" in issues[0]


def test_accepts_correct_number_of_days_after_delivery() -> None:
    request = build_decision_request(
        get_scenario_view("outdated-context")
    )

    issues = audit_date_claims(
        request,
        "The request was 35 days after delivery.",
    )

    assert issues == ()

def test_flags_wrong_before_cutoff_claim() -> None:
    request = build_decision_request(
        get_scenario_view("outdated-context")
    )

    issues = audit_date_claims(
        request,
        "The order was placed before the 2026-09-01 cutoff.",
    )

    assert len(issues) == 1
    assert "2026-09-02" in issues[0]


def test_invalid_cutoff_date_is_reported_not_crashed() -> None:
    request = build_decision_request(
        get_scenario_view("outdated-context")
    )

    issues = audit_date_claims(
        request,
        "The order was placed before 2026-13-01.",
    )

    assert len(issues) == 1
    assert "invalid" in issues[0]
