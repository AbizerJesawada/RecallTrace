from pydantic import BaseModel, ConfigDict, Field

from recalltrace.decision.models import DecisionOutcome


class DecisionResponse(BaseModel):
    """Decision returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    scenario_id: str
    outcome: DecisionOutcome
    reason: str
    used_evidence_ids: list[str]
    missing_information: list[str]
    confidence: float = Field(ge=0, le=1)
    provider: str

class DecisionComparisonResponse(BaseModel):
    """Decisions before and after a memory change."""

    model_config = ConfigDict(from_attributes=True)

    baseline: DecisionResponse
    candidate: DecisionResponse
    outcome_changed: bool
    new_missing_information: list[str]
    target_memory_used: bool


class DecisionAssessmentResponse(BaseModel):
    """Checks against the private expected answers."""

    model_config = ConfigDict(from_attributes=True)

    baseline_matches_expected: bool
    candidate_matches_expected: bool
    introduced_wrong_decision: bool
    lost_ability_to_decide: bool


class PreservationReportResponse(BaseModel):
    """Complete Day 14 result for one scenario."""

    model_config = ConfigDict(from_attributes=True)

    scenario_id: str
    comparison: DecisionComparisonResponse
    assessment: DecisionAssessmentResponse

class AIDecisionAttemptResponse(BaseModel):
    """A valid AI decision or a validation error."""

    model_config = ConfigDict(from_attributes=True)

    result: DecisionResponse | None
    error: str | None
    succeeded: bool


class AIComparisonResponse(BaseModel):
    """AI attempts with original and changed memory."""

    model_config = ConfigDict(from_attributes=True)

    baseline: AIDecisionAttemptResponse
    candidate: AIDecisionAttemptResponse
    outcome_changed: bool | None


class AIAssessmentResponse(BaseModel):
    """Checks that may be unknown when an AI attempt fails."""

    model_config = ConfigDict(from_attributes=True)

    baseline_matches_expected: bool | None
    candidate_matches_expected: bool | None
    introduced_wrong_decision: bool | None
    lost_ability_to_decide: bool | None


class AIPreservationReportResponse(BaseModel):
    """Complete Day 16 report for one scenario."""

    model_config = ConfigDict(from_attributes=True)

    scenario_id: str
    comparison: AIComparisonResponse
    assessment: AIAssessmentResponse