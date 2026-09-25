from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from recalltrace.decision.ai_preservation_runner import (
    run_ai_preservation_test,
)
from recalltrace.decision.memory_change import (
    InvalidProposedMemoryChangeError,
)
from recalltrace.decision.ollama_provider import (
    OllamaDecisionProvider,
)
from recalltrace.decision.preservation_runner import (
    run_preservation_test,
)
from recalltrace.decision.provider import DecisionProvider
from recalltrace.decision.runner import run_scenario_decision
from recalltrace.decision.scenario_evaluator import (
    ScenarioReturnEvaluator,
)
from recalltrace.decision.schemas import (
    AIPreservationReportResponse,
    DecisionResponse,
    PreservationReportResponse,
)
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


def get_ai_decision_provider() -> DecisionProvider:
    return OllamaDecisionProvider()


DecisionProviderDependency = Annotated[
    DecisionProvider,
    Depends(get_decision_provider),
]

AIDecisionProviderDependency = Annotated[
    DecisionProvider,
    Depends(get_ai_decision_provider),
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


@router.post(
    "/scenarios/{scenario_id}/preservation-test",
    response_model=PreservationReportResponse,
)
def test_decision_preservation(
    scenario_id: str,
    provider: DecisionProviderDependency,
) -> PreservationReportResponse:
    """Compare decisions before and after a proposed memory change."""

    try:
        report = run_preservation_test(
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
    except InvalidProposedMemoryChangeError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error

    return PreservationReportResponse.model_validate(report)


@router.post(
    "/scenarios/{scenario_id}/ai-preservation-test",
    response_model=AIPreservationReportResponse,
)
def test_ai_decision_preservation(
    scenario_id: str,
    provider: AIDecisionProviderDependency,
) -> AIPreservationReportResponse:
    """Compare AI attempts before and after a memory change."""

    try:
        report = run_ai_preservation_test(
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
    except InvalidProposedMemoryChangeError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error

    return AIPreservationReportResponse.model_validate(report)