from recalltrace.decision.models import DecisionResult
from recalltrace.decision.provider import DecisionProvider
from recalltrace.decision.scenario_adapter import (
    build_decision_request,
)
from recalltrace.scenarios.loader import get_scenario_view


def run_scenario_decision(
    *,
    scenario_id: str,
    provider: DecisionProvider,
) -> DecisionResult:
    """Run one decision using the public scenario data."""

    scenario = get_scenario_view(scenario_id)
    request = build_decision_request(scenario)

    return provider.evaluate(request)