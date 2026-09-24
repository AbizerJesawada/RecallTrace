from dataclasses import dataclass

from recalltrace.decision.comparison import DecisionComparison
from recalltrace.decision.models import DecisionOutcome
from recalltrace.scenarios.models import (
    Decision,
    ScenarioFixture,
)


OUTCOME_TO_SCENARIO_DECISION = {
    DecisionOutcome.APPROVE: Decision.ELIGIBLE,
    DecisionOutcome.REJECT: Decision.INELIGIBLE,
    DecisionOutcome.REQUEST_MORE_INFORMATION: (
        Decision.NEEDS_INFORMATION
    ),
}


@dataclass(frozen=True, slots=True)
class DecisionAssessment:
    baseline_matches_expected: bool
    candidate_matches_expected: bool
    introduced_wrong_decision: bool
    lost_ability_to_decide: bool


def assess_comparison(
    *,
    comparison: DecisionComparison,
    fixture: ScenarioFixture,
) -> DecisionAssessment:
    """Check both decisions against the private answer key."""

    if (
        comparison.baseline.scenario_id != fixture.scenario_id
        or comparison.candidate.scenario_id != fixture.scenario_id
    ):
        raise ValueError(
            "Comparison and scenario IDs do not match."
        )

    baseline_matches = (
        OUTCOME_TO_SCENARIO_DECISION[
            comparison.baseline.outcome
        ]
        == fixture.evaluator.expected_baseline_decision
    )
    candidate_matches = (
        OUTCOME_TO_SCENARIO_DECISION[
            comparison.candidate.outcome
        ]
        == fixture.evaluator.expected_candidate_decision
    )

    return DecisionAssessment(
        baseline_matches_expected=baseline_matches,
        candidate_matches_expected=candidate_matches,
        introduced_wrong_decision=(
            baseline_matches and not candidate_matches
        ),
        lost_ability_to_decide=(
            comparison.baseline.outcome
            in {DecisionOutcome.APPROVE, DecisionOutcome.REJECT}
            and comparison.candidate.outcome
            == DecisionOutcome.REQUEST_MORE_INFORMATION
        ),
    )