from dataclasses import replace

from recalltrace.decision.assessment import assess_comparison
from recalltrace.decision.comparison import compare_memory_change
from recalltrace.decision.models import DecisionOutcome
from recalltrace.decision.scenario_adapter import (
    build_decision_request,
)
from recalltrace.decision.scenario_evaluator import (
    ScenarioReturnEvaluator,
)
from recalltrace.scenarios.loader import load_scenarios


def get_fixture(scenario_id: str):
    return next(
        fixture
        for fixture in load_scenarios()
        if fixture.scenario_id == scenario_id
    )


def test_detects_lost_ability_to_decide() -> None:
    fixture = get_fixture("forgotten-fact")
    request = build_decision_request(fixture.agent_view())

    comparison = compare_memory_change(
        request=request,
        change=fixture.proposed_change,
        provider=ScenarioReturnEvaluator(),
    )
    assessment = assess_comparison(
        comparison=comparison,
        fixture=fixture,
    )

    assert assessment.baseline_matches_expected is True
    assert assessment.candidate_matches_expected is True
    assert assessment.lost_ability_to_decide is True
    assert assessment.introduced_wrong_decision is False


def test_detects_a_wrong_decision_after_change() -> None:
    fixture = get_fixture("lost-exception")
    request = build_decision_request(fixture.agent_view())

    comparison = compare_memory_change(
        request=request,
        change=fixture.proposed_change,
        provider=ScenarioReturnEvaluator(),
    )

    # Simulate a provider wrongly approving the changed case.
    wrong_candidate = replace(
        comparison.candidate,
        outcome=DecisionOutcome.APPROVE,
    )
    comparison_with_error = replace(
        comparison,
        candidate=wrong_candidate,
    )

    assessment = assess_comparison(
        comparison=comparison_with_error,
        fixture=fixture,
    )

    assert assessment.baseline_matches_expected is True
    assert assessment.candidate_matches_expected is False
    assert assessment.introduced_wrong_decision is True