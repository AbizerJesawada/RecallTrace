from recalltrace.decision.models import (
    DecisionOutcome,
    DecisionRequest,
    DecisionResult,
)


class RuleBasedReturnEvaluator:
    """Make return decisions from structured demo facts."""

    def evaluate(self, request: DecisionRequest) -> DecisionResult:
        facts = {
            item.evidence_id: item.content.strip().lower()
            for item in request.evidence
        }

        item_type = facts.get("order-item-type")
        condition = facts.get("order-condition")

        missing = []
        if item_type is None:
            missing.append("order-item-type")
        if condition is None:
            missing.append("order-condition")

        if missing:
            return self._need_information(request, missing)

        unsupported = []

        if item_type not in {"standard", "personalized"}:
            unsupported.append("valid order-item-type")

        if condition not in {"damaged", "undamaged"}:
            unsupported.append("valid order-condition")

        if unsupported:
            return self._need_information(
                request,
                unsupported,
            )

        if item_type == "personalized" and condition == "damaged":
            policy_id = "policy-damaged-personalized"
        elif item_type == "personalized":
            policy_id = "policy-personalized"
        else:
            policy_id = "policy-standard"

        policy = facts.get(policy_id)

        if policy not in {"allow", "deny"}:
            return self._need_information(request, [policy_id])

        outcome = (
            DecisionOutcome.APPROVE
            if policy == "allow"
            else DecisionOutcome.REJECT
        )

        return DecisionResult(
            scenario_id=request.scenario_id,
            outcome=outcome,
            reason=f"Applied the rule in {policy_id}.",
            used_evidence_ids=(
                "order-item-type",
                "order-condition",
                policy_id,
            ),
            missing_information=(),
            confidence=1.0,
            provider="local-rules",
        )

    def _need_information(
        self,
        request: DecisionRequest,
        missing: list[str],
    ) -> DecisionResult:
        return DecisionResult(
            scenario_id=request.scenario_id,
            outcome=DecisionOutcome.REQUEST_MORE_INFORMATION,
            reason="Required facts or policy are missing or unsupported.",
            used_evidence_ids=(),
            missing_information=tuple(missing),
            confidence=0.0,
            provider="local-rules",
        )