from dataclasses import dataclass

from recalltrace.decision.ai_comparison import AIComparison
from recalltrace.decision.assessment import (
    OUTCOME_TO_SCENARIO_DECISION,
)
from recalltrace.decision.models import DecisionOutcome
from recalltrace.scenarios.models import ScenarioFixture


@dataclass(frozen=True, slots=True)
class AIAssessment:
    baseline_matches_expected: bool | None
    candidate_matches_expected: bool | None
    introduced_wrong_decision: bool | None
    lost_ability_to_decide: bool | None


def assess_ai_comparison(
    *,
    comparison: AIComparison,
    fixture: ScenarioFixture,
) -> AIAssessment:
    """Check valid AI decisions against the private answer key."""

    baseline = comparison.baseline.result
    candidate = comparison.candidate.result

    for result in (baseline, candidate):
        if (
            result is not None
            and result.scenario_id != fixture.scenario_id
        ):
            raise ValueError(
                "Decision and scenario IDs do not match."
            )

    baseline_matches = (
        None
        if baseline is None
        else OUTCOME_TO_SCENARIO_DECISION[baseline.outcome]
        == fixture.evaluator.expected_baseline_decision
    )
    candidate_matches = (
        None
        if candidate is None
        else OUTCOME_TO_SCENARIO_DECISION[candidate.outcome]
        == fixture.evaluator.expected_candidate_decision
    )

    if baseline is None or candidate is None:
        introduced_wrong = None
        lost_ability = None
    else:
        introduced_wrong = (
            baseline_matches is True
            and candidate_matches is False
        )
        lost_ability = (
            baseline.outcome
            in {
                DecisionOutcome.APPROVE,
                DecisionOutcome.REJECT,
            }
            and candidate.outcome
            == DecisionOutcome.REQUEST_MORE_INFORMATION
        )

    return AIAssessment(
        baseline_matches_expected=baseline_matches,
        candidate_matches_expected=candidate_matches,
        introduced_wrong_decision=introduced_wrong,
        lost_ability_to_decide=lost_ability,
    )