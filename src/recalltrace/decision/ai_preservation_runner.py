from dataclasses import dataclass

from recalltrace.decision.ai_assessment import (
    AIAssessment,
    assess_ai_comparison,
)
from recalltrace.decision.ai_comparison import (
    AIComparison,
    compare_ai_memory_change,
)
from recalltrace.decision.provider import DecisionProvider
from recalltrace.decision.scenario_adapter import (
    build_decision_request,
)
from recalltrace.scenarios.loader import (
    ScenarioNotFoundError,
    load_scenarios,
)


@dataclass(frozen=True, slots=True)
class AIPreservationReport:
    scenario_id: str
    comparison: AIComparison
    assessment: AIAssessment


def run_ai_preservation_test(
    *,
    scenario_id: str,
    provider: DecisionProvider,
) -> AIPreservationReport:
    """Test the AI before and after a proposed memory change."""

    fixture = next(
        (
            item
            for item in load_scenarios()
            if item.scenario_id == scenario_id
        ),
        None,
    )

    if fixture is None:
        raise ScenarioNotFoundError(
            f"Unknown scenario: {scenario_id}"
        )

    # The AI sees the scenario, but not the private answer key.
    request = build_decision_request(
        fixture.agent_view()
    )

    comparison = compare_ai_memory_change(
        request=request,
        change=fixture.proposed_change,
        provider=provider,
    )

    # Only after both attempts do we check the correct answers.
    assessment = assess_ai_comparison(
        comparison=comparison,
        fixture=fixture,
    )

    return AIPreservationReport(
        scenario_id=scenario_id,
        comparison=comparison,
        assessment=assessment,
    )