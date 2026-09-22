from types import SimpleNamespace

import pytest

from recalltrace.context.ollama_summary import (
    OllamaSummaryGenerationError,
    OllamaSummaryGenerator,
)
from recalltrace.context.working_memory import (
    WorkingMemoryStore,
)


class FakeOllamaClient:
    """Return a controlled response without running Ollama."""

    def __init__(self, response_text: str) -> None:
        self.response_text = response_text
        self.last_request = None

    def chat(self, **kwargs):
        self.last_request = kwargs

        return SimpleNamespace(
            message=SimpleNamespace(
                content=self.response_text
            )
        )

class FailingOllamaClient:
    """Simulate Ollama being unavailable."""

    def chat(self, **kwargs):
        raise ConnectionError("Ollama is offline")


def create_old_messages():
    store = WorkingMemoryStore()

    store.add_item(
        session_id="demo",
        role="user",
        content="Returns are allowed within 30 days.",
    )
    store.add_item(
        session_id="demo",
        role="assistant",
        content="Personalized products cannot be returned.",
    )

    return store.get_context("demo")


def test_generates_summary_with_ollama() -> None:
    fake_client = FakeOllamaClient(
        "Personalized products are excluded "
        "from the 30-day return policy."
    )

    generator = OllamaSummaryGenerator(
        client=fake_client,
    )

    summary = generator(create_old_messages())

    assert "Personalized products" in summary
    assert fake_client.last_request["model"] == (
        "granite4.2:8b"
    )

    messages = fake_client.last_request["messages"]

    assert "Do not invent information" in (
        messages[0]["content"]
    )
    assert "Returns are allowed within 30 days" in (
        messages[1]["content"]
    )


def test_rejects_empty_ollama_summary() -> None:
    generator = OllamaSummaryGenerator(
        client=FakeOllamaClient("   "),
    )

    with pytest.raises(OllamaSummaryGenerationError):
        generator(create_old_messages())


def test_rejects_oversized_ollama_summary() -> None:
    generator = OllamaSummaryGenerator(
        client=FakeOllamaClient("X" * 20),
        maximum_summary_characters=10,
    )

    with pytest.raises(OllamaSummaryGenerationError):
        generator(create_old_messages())

def test_converts_ollama_failure_to_safe_error() -> None:
    generator = OllamaSummaryGenerator(
        client=FailingOllamaClient(),
    )

    with pytest.raises(
        OllamaSummaryGenerationError,
        match="Ollama could not generate a summary",
    ):
        generator(create_old_messages())