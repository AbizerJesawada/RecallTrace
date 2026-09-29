from datetime import date

from recalltrace.decision.models import DecisionRequest, DecisionResult
from recalltrace.decision.reason_audit import (
    CUTOFF_CLAIM,
    DAY_CLAIM,
    audit_date_claims,
)


class ReturnDateCheck:
    """Check supported return-date claims using visible evidence only."""

    def check(
        self,
        request: DecisionRequest,
        result: DecisionResult,
    ) -> tuple[str, ...] | None:
        visible_facts = {
            item.evidence_id: item.content.strip()
            for item in request.evidence
        }

        def has_date(evidence_id: str) -> bool:
            value = visible_facts.get(evidence_id)
            if value is None:
                return False
            try:
                date.fromisoformat(value)
            except ValueError:
                return False
            return True

        has_day_claim = (
            has_date("return-requested-at")
            and any(
                has_date(
                    "order-placed-at"
                    if match.group(2).lower() == "placement"
                    else "order-delivered-at"
                )
                for match in DAY_CLAIM.finditer(result.reason)
            )
        )
        has_cutoff_claim = (
            has_date("order-placed-at")
            and CUTOFF_CLAIM.search(result.reason) is not None
        )

        if not (has_day_claim or has_cutoff_claim):
            return None

        return audit_date_claims(request, result.reason)
