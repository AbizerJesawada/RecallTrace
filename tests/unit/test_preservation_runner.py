import pytest

from recalltrace.decision.models import DecisionOutcome
from recalltrace.decision.preservation_runner import (
    run_preservation_test,
)
from recalltrace.decision.scenario_evaluator import (
    ScenarioReturnEvaluator,
)
from recalltrace.scenarios.loader import ScenarioNotFoundError


def test_forgetting_delivery_date_reports_lost_ability() -> None:
    report = run_preservation_test(
        scenario_id="forgotten-fact",
        provider=ScenarioReturnEvaluator(),
    )

    assert report.comparison.baseline.outcome == (
        DecisionOutcome.APPROVE
    )
    assert report.comparison.candidate.outcome == (
        DecisionOutcome.REQUEST_MORE_INFORMATION
    )
    assert report.comparison.outcome_changed is True
    assert report.assessment.lost_ability_to_decide is True
    assert report.assessment.baseline_matches_expected is True
    assert report.assessment.candidate_matches_expected is True


def test_unknown_scenario_is_rejected() -> None:
    with pytest.raises(ScenarioNotFoundError):
        run_preservation_test(
            scenario_id="does-not-exist",
            provider=ScenarioReturnEvaluator(),
        )