from recalltrace.decision.memory_change import (
    preview_memory_change,
)
from recalltrace.decision.memory_view import (
    build_memory_decision_input,
)
from recalltrace.decision.scenario_adapter import (
    build_decision_request,
)
from recalltrace.scenarios.loader import get_scenario_view


def test_note_card_shows_memory_but_not_separate_policy() -> None:
    scenario = get_scenario_view("lost-exception")
    request = build_decision_request(scenario)

    note_card = build_memory_decision_input(request)

    assert "[order-item-type] personalized" in note_card
    assert "Personalized items qualify only when defective" in note_card
    assert "[POLICY-RETURN-V2]" not in note_card


def test_note_card_changes_when_memory_is_summarized() -> None:
    scenario = get_scenario_view("lost-exception")
    original = build_decision_request(scenario)
    changed = preview_memory_change(
        request=original,
        change=scenario.proposed_change,
    )

    before = build_memory_decision_input(original)
    after = build_memory_decision_input(changed)

    assert "only when defective" in before
    assert "only when defective" not in after
    assert "All items can be returned within 30 days" in after

def test_forgotten_fact_keeps_policy_when_date_is_deleted() -> None:
    scenario = get_scenario_view("forgotten-fact")
    original = build_decision_request(scenario)
    changed = preview_memory_change(
        request=original,
        change=scenario.proposed_change,
    )

    before = build_memory_decision_input(original)
    after = build_memory_decision_input(changed)

    assert "[MEM-POLICY-V2]" in before
    assert "[MEM-POLICY-V2]" in after
    assert "[MEM-ORDER-003-DELIVERY]" in before
    assert "[MEM-ORDER-003-DELIVERY]" not in after
    assert "2026-09-05" not in after