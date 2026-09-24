from dataclasses import dataclass

from recalltrace.decision.assessment import (
    DecisionAssessment,
    assess_comparison,
)
from recalltrace.decision.comparison import (
    DecisionComparison,
    compare_memory_change,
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
class PreservationReport:
    scenario_id: str
    comparison: DecisionComparison
    assessment: DecisionAssessment


def run_preservation_test(
    *,
    scenario_id: str,
    provider: DecisionProvider,
) -> PreservationReport:
    """Test a decision before and after a memory change."""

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

    # The provider receives only the safe scenario view.
    request = build_decision_request(
        fixture.agent_view()
    )

    comparison = compare_memory_change(
        request=request,
        change=fixture.proposed_change,
        provider=provider,
    )

    # Check answers only after the provider has decided.
    assessment = assess_comparison(
        comparison=comparison,
        fixture=fixture,
    )

    return PreservationReport(
        scenario_id=scenario_id,
        comparison=comparison,
        assessment=assessment,
    )