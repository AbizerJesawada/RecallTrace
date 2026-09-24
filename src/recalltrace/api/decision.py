from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from recalltrace.decision.provider import DecisionProvider
from recalltrace.decision.runner import run_scenario_decision
from recalltrace.decision.scenario_evaluator import (
    ScenarioReturnEvaluator,
)
from recalltrace.decision.schemas import DecisionResponse
from recalltrace.scenarios.loader import (
    ScenarioLoadError,
    ScenarioNotFoundError,
)


router = APIRouter(
    prefix="/decisions",
    tags=["decisions"],
)


def get_decision_provider() -> DecisionProvider:
    return ScenarioReturnEvaluator()


DecisionProviderDependency = Annotated[
    DecisionProvider,
    Depends(get_decision_provider),
]


@router.get(
    "/scenarios/{scenario_id}",
    response_model=DecisionResponse,
)
def decide_scenario(
    scenario_id: str,
    provider: DecisionProviderDependency,
) -> DecisionResponse:
    """Evaluate one saved scenario."""

    try:
        result = run_scenario_decision(
            scenario_id=scenario_id,
            provider=provider,
        )
    except ScenarioNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scenario was not found.",
        ) from error
    except ScenarioLoadError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Scenario data could not be loaded.",
        ) from error

    return DecisionResponse.model_validate(result)