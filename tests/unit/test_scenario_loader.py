"""Tests for scenario validation and information boundaries."""

import pytest

from recalltrace.scenarios.loader import (
    ScenarioNotFoundError,
    get_scenario_view,
    list_scenario_summaries,
    load_scenarios,
)


def test_all_three_scenarios_load() -> None:
    """All designed scenario fixtures should pass validation."""

    scenarios = load_scenarios()

    assert {scenario.scenario_id for scenario in scenarios} == {
        "lost-exception",
        "outdated-context",
        "forgotten-fact",
    }


def test_scenario_list_contains_public_summaries() -> None:
    """The list operation should return all scenario summaries."""

    summaries = list_scenario_summaries()

    assert len(summaries) == 3
    assert all(summary.scenario_id for summary in summaries)
    assert all(summary.title for summary in summaries)


def test_agent_view_hides_evaluator_information() -> None:
    """Private expected answers must never enter the agent view."""

    for scenario in load_scenarios():
        public_data = scenario.agent_view().model_dump()

        assert "evaluator" not in public_data
        assert "expected_baseline_decision" not in str(public_data)
        assert "expected_candidate_decision" not in str(public_data)
        assert "failure_hypothesis" not in str(public_data)


def test_agent_view_is_independent_from_fixture() -> None:
    """Changing a returned view must not mutate its source fixture."""

    fixture = load_scenarios()[0]
    view = fixture.agent_view()

    original_content = fixture.memory[0].content
    view.memory[0].content = "CHANGED BY TEST"

    assert fixture.memory[0].content == original_content


def test_unknown_scenario_raises_clear_error() -> None:
    """An unknown scenario ID should not return arbitrary data."""

    with pytest.raises(ScenarioNotFoundError):
        get_scenario_view("does-not-exist")