import re
from datetime import date

from recalltrace.decision.models import DecisionRequest


DAY_CLAIM = re.compile(
    r"\b(\d+)\s+days?\s+after\s+(?:order\s+)?"
    r"(placement|delivery)\b",
    re.IGNORECASE,
)

CUTOFF_CLAIM = re.compile(
    r"\bthe\s+order\s+was\s+placed\s+"
    r"(before|on or after)\s+(?:the\s+)?"
    r"(\d{4}-\d{2}-\d{2})\b",
    re.IGNORECASE,
)


def audit_date_claims(
    request: DecisionRequest,
    reason: str,
) -> tuple[str, ...]:
    """Check explicit date claims against facts visible to the AI."""

    visible_facts = {
        item.evidence_id: item.content.strip()
        for item in request.evidence
    }
    issues = []

    requested_text = visible_facts.get("return-requested-at")
    try:
        requested_at = (
            date.fromisoformat(requested_text)
            if requested_text is not None
            else None
        )
    except ValueError:
        requested_at = None

    if requested_at is not None:
        for match in DAY_CLAIM.finditer(reason):
            claimed_days = int(match.group(1))
            anchor_name = match.group(2).lower()

            anchor_id = (
                "order-placed-at"
                if anchor_name == "placement"
                else "order-delivered-at"
            )
            anchor_text = visible_facts.get(anchor_id)

            # Do not check a date the AI was not shown.
            if anchor_text is None:
                continue

            try:
                anchor_date = date.fromisoformat(anchor_text)
            except ValueError:
                continue

            actual_days = (requested_at - anchor_date).days

            if claimed_days != actual_days:
                issues.append(
                    f"{claimed_days} days after {anchor_name} "
                    f"is incorrect; actual gap is {actual_days} days."
                )

    placed_text = visible_facts.get("order-placed-at")
    if placed_text is not None:
        try:
            placed_at = date.fromisoformat(placed_text)
        except ValueError:
            placed_at = None

        if placed_at is not None:
            for match in CUTOFF_CLAIM.finditer(reason):
                relationship = match.group(1).lower()
                try:
                    cutoff = date.fromisoformat(match.group(2))
                except ValueError:
                    issues.append(
                        f"The claimed cutoff date {match.group(2)} "
                        "is invalid."
                    )
                    continue

                claim_is_true = (
                    placed_at < cutoff
                    if relationship == "before"
                    else placed_at >= cutoff
                )

                if not claim_is_true:
                    issues.append(
                        f"The claim that the order was placed "
                        f"{relationship} {cutoff.isoformat()} "
                        f"is incorrect; it was placed on "
                        f"{placed_at.isoformat()}."
                    )

    return tuple(issues)
