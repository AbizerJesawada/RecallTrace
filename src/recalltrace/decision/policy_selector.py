from collections.abc import Sequence

from recalltrace.scenarios.models import OrderFacts, PolicySource


class AmbiguousPolicyError(ValueError):
    """Raised when more than one policy matches an order."""


def select_applicable_policy(
    *,
    order: OrderFacts,
    policies: Sequence[PolicySource],
) -> PolicySource | None:
    """Choose the policy active when the order was placed."""

    matching = [
        policy
        for policy in policies
        if (
            policy.effective_from is None
            or order.placed_at >= policy.effective_from
        )
        and (
            policy.effective_to is None
            or order.placed_at <= policy.effective_to
        )
    ]

    if len(matching) > 1:
        raise AmbiguousPolicyError(
            "More than one policy applies to this order."
        )

    return matching[0] if matching else None