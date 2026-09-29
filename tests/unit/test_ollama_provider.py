import json
from types import SimpleNamespace

import pytest

from recalltrace.decision.models import DecisionOutcome
from recalltrace.decision.ollama_provider import (
    OllamaDecisionError,
    OllamaDecisionProvider,
)
from recalltrace.decision.scenario_adapter import (
    build_decision_request,
)
from recalltrace.scenarios.loader import get_scenario_view


class FakeOllamaClient:
    def __init__(self, answer: dict) -> None:
        self.answer = answer
        self.last_request = None

    def chat(self, **kwargs):
        self.last_request = kwargs
        return SimpleNamespace(
            message=SimpleNamespace(
                content=json.dumps(self.answer)
            )
        )


def make_request():
    scenario = get_scenario_view("lost-exception")
    return build_decision_request(scenario)


def test_decides_using_visible_memory() -> None:
    fake_client = FakeOllamaClient({
        "outcome": "reject",
        "reason": "The personalized item is not defective.",
        "used_evidence_ids": [
            "order-item-type",
            "order-condition",
            "MEM-POLICY-V2",
        ],
        "missing_information": [],
        "confidence": 0.9,
    })

    result = OllamaDecisionProvider(
        client=fake_client,
    ).evaluate(make_request())

    assert result.outcome == DecisionOutcome.REJECT
    assert result.provider == "ollama"
    assert "MEM-POLICY-V2" in result.used_evidence_ids

    note_card = fake_client.last_request["messages"][1]["content"]
    assert "only when defective" in note_card
    assert "[POLICY-RETURN-V2]" not in note_card


def test_rejects_evidence_not_on_note_card() -> None:
    fake_client = FakeOllamaClient({
        "outcome": "reject",
        "reason": "I used the separate policy.",
        "used_evidence_ids": ["POLICY-RETURN-V2"],
        "missing_information": [],
        "confidence": 0.9,
    })

    with pytest.raises(
        OllamaDecisionError,
        match="evidence it was not shown",
    ):
        OllamaDecisionProvider(
            client=fake_client,
        ).evaluate(make_request())


def test_rejects_invalid_model_answer() -> None:
    fake_client = FakeOllamaClient({
        "outcome": "maybe",
        "reason": "Unsure.",
        "used_evidence_ids": [],
        "missing_information": [],
        "confidence": 0.5,
    })

    with pytest.raises(
        OllamaDecisionError,
        match="invalid decision",
    ):
        OllamaDecisionProvider(
            client=fake_client,
        ).evaluate(make_request())

def test_accepts_brackets_around_visible_evidence_ids() -> None:
    fake_client = FakeOllamaClient({
        "outcome": "reject",
        "reason": "The item is not defective.",
        "used_evidence_ids": [
            "[order-condition]",
            "[MEM-POLICY-V2]",
        ],
        "missing_information": [],
        "confidence": 0.9,
    })

    result = OllamaDecisionProvider(
        client=fake_client,
    ).evaluate(make_request())

    assert result.used_evidence_ids == (
        "order-condition",
        "MEM-POLICY-V2",
    )


def test_request_for_more_information_must_name_missing_fact() -> None:
    fake_client = FakeOllamaClient({
        "outcome": "request_more_information",
        "reason": "More information is needed.",
        "used_evidence_ids": ["order-item-type"],
        "missing_information": [],
        "confidence": 0.5,
    })

    with pytest.raises(
        OllamaDecisionError,
        match="without naming what is missing",
    ):
        OllamaDecisionProvider(
            client=fake_client,
        ).evaluate(make_request())

def test_rejects_missing_fact_that_is_already_visible() -> None:
    fake_client = FakeOllamaClient({
        "outcome": "request_more_information",
        "reason": "I need the order condition.",
        "used_evidence_ids": ["order-item-type"],
        "missing_information": ["order-condition"],
        "confidence": 0.4,
    })

    with pytest.raises(
        OllamaDecisionError,
        match="already available",
    ):
        OllamaDecisionProvider(
            client=fake_client,
        ).evaluate(make_request())


def test_retries_once_when_missing_fact_is_not_named() -> None:
    answers = [
        {
            "outcome": "request_more_information",
            "reason": "I need more information.",
            "used_evidence_ids": ["order-item-type"],
            "missing_information": [],
            "confidence": 0.5,
        },
        {
            "outcome": "reject",
            "reason": "The personalized item is not defective.",
            "used_evidence_ids": [
                "order-item-type",
                "order-condition",
                "MEM-POLICY-V2",
            ],
            "missing_information": [],
            "confidence": 0.9,
        },
    ]

    class SequencedClient:
        def __init__(self) -> None:
            self.calls = []

        def chat(self, **kwargs):
            self.calls.append(kwargs)
            answer = answers[len(self.calls) - 1]
            return SimpleNamespace(
                message=SimpleNamespace(
                    content=json.dumps(answer)
                )
            )

    client = SequencedClient()
    result = OllamaDecisionProvider(
        client=client,
    ).evaluate(make_request())

    assert result.outcome == DecisionOutcome.REJECT
    assert len(client.calls) == 2

def test_rejects_wrong_day_count_in_reason() -> None:
    request = build_decision_request(
        get_scenario_view("outdated-context")
    )
    fake_client = FakeOllamaClient({
        "outcome": "reject",
        "reason": "The request was 48 days after placement.",
        "used_evidence_ids": [
            "order-placed-at",
            "return-requested-at",
            "MEM-POLICY-V2",
        ],
        "missing_information": [],
        "confidence": 0.9,
    })

    with pytest.raises(
        OllamaDecisionError,
        match="decision check",
    ):
        OllamaDecisionProvider(
            client=fake_client,
        ).evaluate(request)


def test_project_supplied_check_can_reject_model_answer() -> None:
    class ProjectCheck:
        def check(self, request, result) -> tuple[str, ...]:
            return ("Project-defined check failed.",)

    fake_client = FakeOllamaClient({
        "outcome": "reject",
        "reason": "The item is not defective.",
        "used_evidence_ids": [
            "order-condition",
            "MEM-POLICY-V2",
        ],
        "missing_information": [],
        "confidence": 0.8,
    })

    with pytest.raises(
        OllamaDecisionError,
        match="Project-defined check failed",
    ):
        OllamaDecisionProvider(
            client=fake_client,
            checks=(ProjectCheck(),),
        ).evaluate(make_request())
