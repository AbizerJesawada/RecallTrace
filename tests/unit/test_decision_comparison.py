from recalltrace.decision.comparison import (
    compare_memory_change,
)
from recalltrace.decision.models import DecisionOutcome
from recalltrace.decision.scenario_adapter import (
    build_decision_request,
)
from recalltrace.decision.scenario_evaluator import (
    ScenarioReturnEvaluator,
)
from recalltrace.scenarios.loader import get_scenario_view


def test_forgetting_delivery_date_changes_decision() -> None:
    scenario = get_scenario_view("forgotten-fact")
    request = build_decision_request(scenario)

    comparison = compare_memory_change(
        request=request,
        change=scenario.proposed_change,
        provider=ScenarioReturnEvaluator(),
    )

    assert comparison.baseline.outcome == DecisionOutcome.APPROVE
    assert (
        comparison.candidate.outcome
        == DecisionOutcome.REQUEST_MORE_INFORMATION
    )
    assert comparison.outcome_changed is True
    assert comparison.new_missing_information == (
        "order-delivered-at",
    )
    assert comparison.target_memory_used is True

def test_unchanged_answer_does_not_prove_summary_is_safe() -> None:
    scenario = get_scenario_view("lost-exception")
    request = build_decision_request(scenario)

    comparison = compare_memory_change(
        request=request,
        change=scenario.proposed_change,
        provider=ScenarioReturnEvaluator(),
    )

    assert comparison.baseline.outcome == DecisionOutcome.REJECT
    assert comparison.candidate.outcome == DecisionOutcome.REJECT
    assert comparison.outcome_changed is False
    assert comparison.target_memory_used is False