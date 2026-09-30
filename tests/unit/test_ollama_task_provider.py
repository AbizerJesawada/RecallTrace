import json
from types import SimpleNamespace

import pytest

from recalltrace.decision.ollama_task_provider import (
    OllamaTaskError,
    OllamaTaskProvider,
)
from recalltrace.decision.task_models import (
    TaskEvidence,
    TaskRequest,
    TaskStatus,
)


class FakeClient:
    def __init__(self, answer: dict | str) -> None:
        self.answer = answer
        self.last_request = None

    def chat(self, **kwargs):
        self.last_request = kwargs
        content = (
            self.answer
            if isinstance(self.answer, str)
            else json.dumps(self.answer)
        )
        return SimpleNamespace(
            message=SimpleNamespace(content=content)
        )


def make_request() -> TaskRequest:
    return TaskRequest(
        task_id="project-version",
        question="Which Python version does this project use?",
        evidence=(
            TaskEvidence(
                evidence_id="memory-python",
                content="This project uses Python 3.11.",
                kind="memory",
            ),
        ),
    )


def test_answers_open_text_task_without_shop_prompt() -> None:
    client = FakeClient({
        "status": "answered",
        "answer": "Python 3.11",
        "reason": "The project memory states the version.",
        "used_evidence_ids": ["[memory-python]"],
        "missing_information": [],
    })

    result = OllamaTaskProvider(
        client=client,
        task_instructions="Use project-version evidence.",
    ).evaluate(make_request())

    assert result.status == TaskStatus.ANSWERED
    assert result.answer == "Python 3.11"
    assert result.used_evidence_ids == ("memory-python",)
    system_text = client.last_request["messages"][0]["content"]
    assert "return policy" not in system_text.lower()
    assert "Use project-version evidence." in system_text
    assert "Python 3.11" in client.last_request["messages"][1]["content"]


def test_missing_information_is_a_valid_outcome() -> None:
    client = FakeClient({
        "status": "needs_information",
        "answer": None,
        "reason": "The version is not provided.",
        "used_evidence_ids": [],
        "missing_information": ["project-python-version"],
    })

    result = OllamaTaskProvider(client=client).evaluate(
        TaskRequest("missing-version", "What version?", ())
    )

    assert result.status == TaskStatus.NEEDS_INFORMATION
    assert result.answer is None
    assert result.missing_information == ("project-python-version",)


def test_unseen_evidence_is_rejected() -> None:
    client = FakeClient({
        "status": "answered",
        "answer": "Python 3.11",
        "reason": "A hidden file says so.",
        "used_evidence_ids": ["hidden-file"],
        "missing_information": [],
    })

    with pytest.raises(OllamaTaskError, match="not shown"):
        OllamaTaskProvider(client=client).evaluate(make_request())


def test_inconsistent_answer_is_rejected() -> None:
    client = FakeClient({
        "status": "needs_information",
        "answer": None,
        "reason": "More facts are needed.",
        "used_evidence_ids": [],
        "missing_information": [],
    })

    with pytest.raises(OllamaTaskError, match="inconsistent"):
        OllamaTaskProvider(client=client).evaluate(make_request())


def test_invalid_json_is_rejected() -> None:
    with pytest.raises(OllamaTaskError, match="invalid task JSON"):
        OllamaTaskProvider(client=FakeClient("not JSON")).evaluate(
            make_request()
        )
