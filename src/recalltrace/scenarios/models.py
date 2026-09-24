"""Validated domain models for RecallTrace scenarios."""

from datetime import date
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    """Base model that rejects unexpected fields."""

    model_config = ConfigDict(extra="forbid")


class Decision(StrEnum):
    """Supported decisions produced by the support agent."""

    ELIGIBLE = "eligible"
    INELIGIBLE = "ineligible"
    NEEDS_INFORMATION = "needs_information"
    NEEDS_HUMAN_REVIEW = "needs_human_review"


class PolicySource(StrictModel):
    """A versioned fictional policy available to the agent."""

    policy_id: str
    name: str
    content: str
    return_window_days: int | None = Field(
        default=None,
        ge=1,
    )
    personalized_requires_defect: bool | None = None
    effective_from: date | None = None
    effective_to: date | None = None


class OrderFacts(StrictModel):
    """Synthetic order information available in a scenario."""

    order_id: str
    placed_at: date
    delivered_at: date | None
    return_requested_at: date
    item_category: Literal["standard", "personalized"]
    defective: bool | None
    unavailable_fields: list[str] = Field(default_factory=list)


class MemoryRecord(StrictModel):
    """A memory visible to the agent at scenario start."""

    memory_id: str
    layer: Literal["long_term", "short_term"]
    content: str
    source_ids: list[str]
    version: int = Field(ge=1)
    state: Literal["active", "stale"]


class ProposedMemoryChange(StrictModel):
    """A memory change that RecallTrace must test."""

    operation: Literal["summarize", "update", "delete"]
    target_memory_ids: list[str]
    proposed_content: str | None


class ScenarioView(StrictModel):
    """Scenario information that may be sent to the agent."""

    scenario_id: str
    title: str
    description: str
    policies: list[PolicySource]
    order: OrderFacts
    memory: list[MemoryRecord]
    proposed_change: ProposedMemoryChange


class EvaluatorSpec(StrictModel):
    """Private answer key that must never enter the agent view."""

    expected_baseline_decision: Decision
    expected_candidate_decision: Decision
    failure_hypothesis: str
    notes: str


AGENT_VIEW_FIELDS = {
    "scenario_id",
    "title",
    "description",
    "policies",
    "order",
    "memory",
    "proposed_change",
}


class ScenarioFixture(ScenarioView):
    """Complete developer fixture containing private evaluation data."""

    evaluator: EvaluatorSpec

    def agent_view(self) -> ScenarioView:
        """Return an explicit allowlist projection for the agent."""

        public_data = self.model_dump(include=AGENT_VIEW_FIELDS)
        return ScenarioView.model_validate(public_data)


class ScenarioSummary(StrictModel):
    """Small scenario representation returned by the list endpoint."""

    scenario_id: str
    title: str
    description: str