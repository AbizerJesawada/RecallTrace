from recalltrace.decision.scenario_adapter import (
    build_decision_request,
)
from recalltrace.scenarios.loader import get_scenario_view


def test_adapter_collects_order_policy_and_memory() -> None:
    scenario = get_scenario_view("lost-exception")

    request = build_decision_request(scenario)

    facts = {
        item.evidence_id: item.content
        for item in request.evidence
    }

    assert request.scenario_id == "lost-exception"
    assert facts["order-item-type"] == "personalized"
    assert facts["order-condition"] == "undamaged"
    assert facts["order-delivered-at"] == "2026-09-05"
    assert "POLICY-RETURN-V2" in facts
    assert "MEM-POLICY-V2" in facts