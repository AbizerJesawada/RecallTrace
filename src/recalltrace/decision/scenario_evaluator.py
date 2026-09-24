from recalltrace.decision.delivery_date import find_delivery_date
from recalltrace.decision.models import (
    DecisionOutcome,
    DecisionRequest,
    DecisionResult,
)
from recalltrace.decision.policy_selector import (
    AmbiguousPolicyError,
    select_applicable_policy,
)


class ScenarioReturnEvaluator:
    """Evaluate a return using structured scenario rules."""

    def evaluate(self, request: DecisionRequest) -> DecisionResult:
        order = request.order

        if order is None:
            return self._need_information(
                request,
                "order",
            )

        try:
            policy = select_applicable_policy(
                order=order,
                policies=request.policies,
            )
        except AmbiguousPolicyError:
            return self._need_information(
                request,
                "unambiguous-policy",
            )

        if policy is None:
            return self._need_information(
                request,
                "applicable-policy",
            )

        if policy.return_window_days is None:
            return self._need_information(
                request,
                "return-window-days",
            )

        delivery = find_delivery_date(request)

        if delivery is None:
            return self._need_information(
                request,
                "order-delivered-at",
            )

        days_since_delivery = (
            order.return_requested_at - delivery.delivered_at
        ).days

        if days_since_delivery < 0:
            return self._need_information(
                request,
                "valid-return-date",
            )

        used_ids = (
            "order-placed-at",
            "return-requested-at",
            delivery.evidence_id,
            policy.policy_id,
        )

        if days_since_delivery > policy.return_window_days:
            return DecisionResult(
                scenario_id=request.scenario_id,
                outcome=DecisionOutcome.REJECT,
                reason="The return window has expired.",
                used_evidence_ids=used_ids,
                missing_information=(),
                confidence=1.0,
                provider="scenario-rules",
            )

        if order.item_category == "personalized":
            if policy.personalized_requires_defect is None:
                return self._need_information(
                    request,
                    "personalized-item-rule",
                )

            if policy.personalized_requires_defect:
                if order.defective is None:
                    return self._need_information(
                        request,
                        "order-condition",
                    )

                if not order.defective:
                    return DecisionResult(
                        scenario_id=request.scenario_id,
                        outcome=DecisionOutcome.REJECT,
                        reason=(
                            "Personalized items must be defective "
                            "to qualify for a return."
                        ),
                        used_evidence_ids=used_ids + (
                            "order-item-type",
                            "order-condition",
                        ),
                        missing_information=(),
                        confidence=1.0,
                        provider="scenario-rules",
                    )

        return DecisionResult(
            scenario_id=request.scenario_id,
            outcome=DecisionOutcome.APPROVE,
            reason="The return meets the applicable policy.",
            used_evidence_ids=used_ids + ("order-item-type",),
            missing_information=(),
            confidence=1.0,
            provider="scenario-rules",
        )

    def _need_information(
        self,
        request: DecisionRequest,
        missing_field: str,
    ) -> DecisionResult:
        return DecisionResult(
            scenario_id=request.scenario_id,
            outcome=DecisionOutcome.REQUEST_MORE_INFORMATION,
            reason=f"Cannot decide without {missing_field}.",
            used_evidence_ids=(),
            missing_information=(missing_field,),
            confidence=0.0,
            provider="scenario-rules",
        )