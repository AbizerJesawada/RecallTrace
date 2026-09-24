from datetime import date

from recalltrace.decision.policy_selector import (
    select_applicable_policy,
)
from recalltrace.scenarios.loader import get_scenario_view


def test_order_before_change_uses_old_policy() -> None:
    scenario = get_scenario_view("outdated-context")
    earlier_order = scenario.order.model_copy(
        update={"placed_at": date(2026, 8, 31)}
    )

    policy = select_applicable_policy(
        order=earlier_order,
        policies=scenario.policies,
    )

    assert policy is not None
    assert policy.policy_id == "POLICY-RETURN-V1"
    assert policy.return_window_days == 45


def test_order_after_change_uses_new_policy() -> None:
    scenario = get_scenario_view("outdated-context")

    policy = select_applicable_policy(
        order=scenario.order,
        policies=scenario.policies,
    )

    assert policy is not None
    assert policy.policy_id == "POLICY-RETURN-V2"
    assert policy.return_window_days == 30