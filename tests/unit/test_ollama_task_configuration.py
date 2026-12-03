import json
from types import SimpleNamespace

from recalltrace.decision.ollama_task_provider import OllamaTaskProvider
from recalltrace.decision.task_models import TaskEvidence, TaskRequest


class FakeClient:
    def __init__(self):
        self.sent = None

    def list(self):
        return SimpleNamespace(models=[SimpleNamespace(model="demo:latest", digest="sha256:synthetic")])

    def chat(self, **kwargs):
        self.sent = kwargs
        return SimpleNamespace(message=SimpleNamespace(content=json.dumps({
            "status": "answered", "answer": "Yes", "reason": "Read the note.",
            "used_evidence_ids": ["note"], "missing_information": [],
        })))


def test_configuration_records_the_actual_prompt_settings_and_checkpoint():
    client = FakeClient()
    provider = OllamaTaskProvider(model="demo", client=client, task_instructions="Use the visible rule.")
    configuration = provider.describe_configuration()
    provider.evaluate(TaskRequest("task", "Question?", (TaskEvidence("note", "A fact.", "memory"),)))
    assert configuration["checkpoint_digest"] == "sha256:synthetic"
    assert configuration["configuration_complete"] is True
    assert configuration["system_prompt"] == client.sent["messages"][0]["content"]
    assert configuration["options"] == client.sent["options"]
    assert configuration["format"] == client.sent["format"]
    assert configuration["think"] == client.sent["think"]


def test_unresolvable_checkpoint_is_unknown_instead_of_invented():
    class UnavailableClient(FakeClient):
        def list(self):
            raise RuntimeError("Synthetic unavailable server.")
    configuration = OllamaTaskProvider(client=UnavailableClient()).describe_configuration()
    assert configuration["checkpoint_digest"] is None
    assert configuration["checkpoint_resolution"] == "unavailable"
    assert configuration["configuration_complete"] is False


def test_prompt_contract_asks_for_value_only_answers():
    instructions = OllamaTaskProvider(client=FakeClient()).system_instructions()
    assert "Return only the requested value or values" in instructions
    assert "join them with '; '" in instructions
