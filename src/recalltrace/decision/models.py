from dataclasses import dataclass
from enum import Enum
from recalltrace.scenarios.models import OrderFacts, PolicySource

class DecisionOutcome(str, Enum):
    """Current outcomes for yes/no-style decisions."""

    APPROVE = "approve"
    REJECT = "reject"
    REQUEST_MORE_INFORMATION = (
        "request_more_information"
    )


class EvidenceType(str, Enum):
    """The type of information used for a decision."""

    ORDER_FACT = "order_fact"
    POLICY = "policy"
    MEMORY = "memory"
    CONTEXT = "context"


@dataclass(frozen=True, slots=True)
class DecisionEvidence:
    """One fact or rule available to the evaluator."""

    evidence_id: str
    evidence_type: EvidenceType
    content: str

    def __post_init__(self) -> None:
        if not self.evidence_id.strip():
            raise ValueError(
                "evidence_id cannot be empty"
            )

        if not self.content.strip():
            raise ValueError(
                "evidence content cannot be empty"
            )


@dataclass(frozen=True, slots=True)
class DecisionRequest:
    """Information sent to a decision evaluator."""

    scenario_id: str
    question: str
    evidence: tuple[DecisionEvidence, ...]
    order: OrderFacts | None = None
    policies: tuple[PolicySource, ...] = ()

    def __post_init__(self) -> None:
        if not self.scenario_id.strip():
            raise ValueError("scenario_id cannot be empty")

        if not self.question.strip():
            raise ValueError("question cannot be empty")


@dataclass(frozen=True, slots=True)
class DecisionResult:
    """The decision produced by an evaluator."""

    scenario_id: str
    outcome: DecisionOutcome
    reason: str
    used_evidence_ids: tuple[str, ...]
    missing_information: tuple[str, ...]
    confidence: float
    provider: str

    def __post_init__(self) -> None:
        if not self.reason.strip():
            raise ValueError("reason cannot be empty")

        if not 0 <= self.confidence <= 1:
            raise ValueError(
                "confidence must be between 0 and 1"
            )

        if not self.provider.strip():
            raise ValueError("provider cannot be empty")
