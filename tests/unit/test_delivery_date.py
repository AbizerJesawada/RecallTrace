from dataclasses import replace
from datetime import date

from recalltrace.decision.delivery_date import (
    find_delivery_date,
)
from recalltrace.decision.scenario_adapter import (
    build_decision_request,
)
from recalltrace.scenarios.loader import get_scenario_view


def test_uses_date_from_order() -> None:
    scenario = get_scenario_view("lost-exception")
    request = build_decision_request(scenario)

    result = find_delivery_date(request)

    assert result is not None
    assert result.delivered_at == date(2026, 9, 5)
    assert result.evidence_id == "order-delivered-at"


def test_uses_date_from_memory_when_order_date_is_missing() -> None:
    scenario = get_scenario_view("forgotten-fact")
    request = build_decision_request(scenario)

    result = find_delivery_date(request)

    assert result is not None
    assert result.delivered_at == date(2026, 9, 5)
    assert result.evidence_id == "MEM-ORDER-003-DELIVERY"


def test_date_is_unknown_after_delivery_memory_is_removed() -> None:
    scenario = get_scenario_view("forgotten-fact")
    request = build_decision_request(scenario)

    request_without_memory = replace(
        request,
        evidence=tuple(
            item
            for item in request.evidence
            if item.evidence_id != "MEM-ORDER-003-DELIVERY"
        ),
    )

    assert find_delivery_date(request_without_memory) is None