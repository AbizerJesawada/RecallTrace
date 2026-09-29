from recalltrace.decision.ai_assessment import (
    assess_ai_comparison,
)
from recalltrace.decision.ai_attempt import DecisionAttempt
from recalltrace.decision.ai_comparison import AIComparison
from recalltrace.decision.models import (
    DecisionOutcome,
    DecisionResult,
)
from recalltrace.scenarios.loader import load_scenarios


def get_fixture(scenario_id):
    return next(
        item
        for item in load_scenarios()
        if item.scenario_id == scenario_id
    )


def answer(
    scenario_id: str,
    outcome: DecisionOutcome,
) -> DecisionAttempt:
    return DecisionAttempt(
        result=DecisionResult(
            scenario_id=scenario_id,
            outcome=outcome,
            reason="Test decision.",
            used_evidence_ids=(),
            missing_information=(),
            confidence=0.9,
            provider="fake-ai",
        ),
        error=None,
    )


def test_detects_wrong_decision_after_bad_summary() -> None:
    fixture = get_fixture("lost-exception")
    comparison = AIComparison(
        baseline=answer(
            "lost-exception",
            DecisionOutcome.REJECT,
        ),
        candidate=answer(
            "lost-exception",
            DecisionOutcome.APPROVE,
        ),
    )

    assessment = assess_ai_comparison(
        comparison=comparison,
        fixture=fixture,
    )

    assert assessment.baseline_matches_expected is True
    assert assessment.candidate_matches_expected is False
    assert assessment.introduced_wrong_decision is True


def test_broken_reply_is_unknown_not_wrong() -> None:
    fixture = get_fixture("lost-exception")
    comparison = AIComparison(
        baseline=DecisionAttempt(
            result=None,
            error="Incomplete AI answer.",
        ),
        candidate=answer(
            "lost-exception",
            DecisionOutcome.APPROVE,
        ),
    )

    assessment = assess_ai_comparison(
        comparison=comparison,
        fixture=fixture,
    )

    assert assessment.baseline_matches_expected is None
    assert assessment.candidate_matches_expected is False
    assert assessment.introduced_wrong_decision is None
    assert assessment.lost_ability_to_decide is None

def test_outdated_policy_failure_is_not_reported_as_success() -> None:
    fixture = get_fixture("outdated-context")
    comparison = AIComparison(
        baseline=answer(
            "outdated-context",
            DecisionOutcome.REQUEST_MORE_INFORMATION,
        ),
        candidate=DecisionAttempt(
            result=None,
            error="Ollama returned an invalid decision.",
        ),
    )

    assessment = assess_ai_comparison(
        comparison=comparison,
        fixture=fixture,
    )

    assert assessment.baseline_matches_expected is False
    assert assessment.candidate_matches_expected is None
    assert assessment.introduced_wrong_decision is None
    assert assessment.lost_ability_to_decide is None