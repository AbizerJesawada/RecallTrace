from dataclasses import replace

from recalltrace.decision.models import DecisionOutcome
from recalltrace.decision.scenario_adapter import (
    build_decision_request,
)
from recalltrace.decision.scenario_evaluator import (
    ScenarioReturnEvaluator,
)
from recalltrace.scenarios.loader import get_scenario_view


def evaluate_scenario(scenario_id: str):
    scenario = get_scenario_view(scenario_id)
    request = build_decision_request(scenario)
    return ScenarioReturnEvaluator().evaluate(request)


def test_undamaged_personalized_item_is_rejected() -> None:
    result = evaluate_scenario("lost-exception")

    assert result.outcome == DecisionOutcome.REJECT
    assert "order-condition" in result.used_evidence_ids


def test_return_after_30_days_is_rejected() -> None:
    result = evaluate_scenario("outdated-context")

    assert result.outcome == DecisionOutcome.REJECT
    assert "POLICY-RETURN-V2" in result.used_evidence_ids


def test_delivery_date_in_memory_allows_decision() -> None:
    result = evaluate_scenario("forgotten-fact")

    assert result.outcome == DecisionOutcome.APPROVE
    assert (
        "MEM-ORDER-003-DELIVERY"
        in result.used_evidence_ids
    )


def test_forgetting_delivery_date_prevents_decision() -> None:
    scenario = get_scenario_view("forgotten-fact")
    request = build_decision_request(scenario)

    request_without_delivery_memory = replace(
        request,
        evidence=tuple(
            item
            for item in request.evidence
            if item.evidence_id != "MEM-ORDER-003-DELIVERY"
        ),
    )

    result = ScenarioReturnEvaluator().evaluate(
        request_without_delivery_memory
    )

    assert (
        result.outcome
        == DecisionOutcome.REQUEST_MORE_INFORMATION
    )
    assert result.missing_information == (
        "order-delivered-at",
    )