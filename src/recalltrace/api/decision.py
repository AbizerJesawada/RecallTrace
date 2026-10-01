import os
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from recalltrace.decision.ai_preservation_runner import (
    run_ai_preservation_test,
)
from recalltrace.decision.laya_review import (
    LayaReviewAdvisor,
    effective_review_priority,
    try_laya_review,
)
from recalltrace.decision.memory_change import (
    InvalidProposedMemoryChangeError,
)
from recalltrace.decision.ollama_provider import (
    OllamaDecisionProvider,
)
from recalltrace.decision.ollama_task_provider import OllamaTaskProvider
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
from recalltrace.decision.task_memory_change import (
    TaskMemoryChange,
)
from recalltrace.decision.task_models import TaskEvidence, TaskRequest
from recalltrace.decision.task_preservation import (
    ExpectedTaskAnswer,
    run_task_preservation_test,
)
from recalltrace.decision.task_provider import TaskProvider
from recalltrace.decision.task_schemas import (
    ExpectedTaskAnswerInput,
    TaskCaseInput,
    TaskMemoryChangeInput,
    TaskPreservationInput,
    TaskPreservationResponse,
    TaskSuiteInput,
    TaskSuiteLayaResponse,
    TaskSuiteResponse,
)
from recalltrace.decision.task_suite import (
    TaskCase,
    TaskSuiteReport,
    run_task_preservation_suite,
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


def get_task_provider() -> TaskProvider:
    return OllamaTaskProvider()


def get_laya_review_advisor() -> LayaReviewAdvisor | None:
    model_path = os.getenv("RECALLTRACE_LAYA_MODEL_DIR", "").strip()
    if not model_path:
        return None
    return LayaReviewAdvisor(model_path=Path(model_path))


DecisionProviderDependency = Annotated[
    DecisionProvider,
    Depends(get_decision_provider),
]

AIDecisionProviderDependency = Annotated[
    DecisionProvider,
    Depends(get_ai_decision_provider),
]

TaskProviderDependency = Annotated[
    TaskProvider,
    Depends(get_task_provider),
]

LayaReviewAdvisorDependency = Annotated[
    LayaReviewAdvisor | None,
    Depends(get_laya_review_advisor),
]


def _expected_task_answer(
    value: ExpectedTaskAnswerInput | None,
) -> ExpectedTaskAnswer | None:
    if value is None:
        return None
    return ExpectedTaskAnswer(
        status=value.status,
        answer=value.answer,
        missing_information=(
            tuple(value.missing_information)
            if value.missing_information is not None
            else None
        ),
    )


def _task_request(
    payload: TaskPreservationInput | TaskCaseInput,
) -> TaskRequest:
    return TaskRequest(
        task_id=payload.task_id,
        question=payload.question,
        evidence=tuple(
            TaskEvidence(
                evidence_id=item.evidence_id,
                content=item.content,
                kind=item.kind,
                subject=item.subject,
                source_id=item.source_id,
                version=item.version,
                state=item.state,
            )
            for item in payload.evidence
        ),
    )


def _task_change(payload: TaskMemoryChangeInput) -> TaskMemoryChange:
    return TaskMemoryChange(
        operation=payload.operation,
        target_evidence_id=payload.target_evidence_id,
        proposed_content=payload.proposed_content,
    )


@router.post(
    "/tasks/preservation-test",
    response_model=TaskPreservationResponse,
)
def test_task_preservation(
    payload: TaskPreservationInput,
    provider: TaskProviderDependency,
) -> TaskPreservationResponse:
    """Preview a memory change for a caller-supplied, non-shop task."""

    try:
        request = _task_request(payload)
        change = _task_change(payload.change)
        report = run_task_preservation_test(
            request=request,
            change=change,
            provider=provider,
            expected_baseline=_expected_task_answer(
                payload.expected_baseline
            ),
            expected_candidate=_expected_task_answer(
                payload.expected_candidate
            ),
        )
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error

    return TaskPreservationResponse.model_validate(report)


def _run_task_suite(
    payload: TaskSuiteInput,
    provider: TaskProvider,
) -> TaskSuiteReport:
    return run_task_preservation_suite(
        cases=tuple(
            TaskCase(
                request=_task_request(case),
                expected_baseline=_expected_task_answer(
                    case.expected_baseline
                ),
                expected_candidate=_expected_task_answer(
                    case.expected_candidate
                ),
            )
            for case in payload.cases
        ),
        change=_task_change(payload.change),
        provider=provider,
    )


@router.post(
    "/tasks/preservation-suite",
    response_model=TaskSuiteResponse,
)
def test_task_preservation_suite(
    payload: TaskSuiteInput,
    provider: TaskProviderDependency,
) -> TaskSuiteResponse:
    """Preview one memory change across several caller-supplied tasks."""

    try:
        report = _run_task_suite(payload, provider)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error

    return TaskSuiteResponse.model_validate(report)


@router.post(
    "/tasks/preservation-suite/laya-review",
    response_model=TaskSuiteLayaResponse,
)
def test_task_suite_with_laya_review(
    payload: TaskSuiteInput,
    provider: TaskProviderDependency,
    advisor: LayaReviewAdvisorDependency,
) -> TaskSuiteLayaResponse:
    """Return an advisory local-Laya priority beside the normal gate."""

    try:
        report = _run_task_suite(payload, provider)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error

    laya_attempt = try_laya_review(report, advisor)
    return TaskSuiteLayaResponse.model_validate({
        "suite": report,
        "laya": laya_attempt,
        "effective_review_priority": effective_review_priority(
            report.review, laya_attempt
        ),
    })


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
