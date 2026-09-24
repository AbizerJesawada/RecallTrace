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