import pytest

from recalltrace.decision.memory_change import (
    InvalidProposedMemoryChangeError,
    preview_memory_change,
)
from recalltrace.decision.scenario_adapter import (
    build_decision_request,
)
from recalltrace.scenarios.loader import get_scenario_view


def test_delete_preview_keeps_original_memory() -> None:
    scenario = get_scenario_view("forgotten-fact")
    original = build_decision_request(scenario)

    candidate = preview_memory_change(
        request=original,
        change=scenario.proposed_change,
    )

    memory_id = "MEM-ORDER-003-DELIVERY"

    assert any(
        item.evidence_id == memory_id
        for item in original.evidence
    )
    assert all(
        item.evidence_id != memory_id
        for item in candidate.evidence
    )


def test_summary_preview_changes_only_candidate_content() -> None:
    scenario = get_scenario_view("lost-exception")
    original = build_decision_request(scenario)

    candidate = preview_memory_change(
        request=original,
        change=scenario.proposed_change,
    )

    memory_id = "MEM-POLICY-V2"
    original_memory = next(
        item for item in original.evidence
        if item.evidence_id == memory_id
    )
    candidate_memory = next(
        item for item in candidate.evidence
        if item.evidence_id == memory_id
    )

    assert "only when defective" in original_memory.content
    assert candidate_memory.content == (
        "All items can be returned within 30 days."
    )


def test_cannot_change_an_order_fact_as_memory() -> None:
    scenario = get_scenario_view("forgotten-fact")
    request = build_decision_request(scenario)
    invalid_change = scenario.proposed_change.model_copy(
        update={"target_memory_ids": ["order-item-type"]}
    )

    with pytest.raises(InvalidProposedMemoryChangeError):
        preview_memory_change(
            request=request,
            change=invalid_change,
        )