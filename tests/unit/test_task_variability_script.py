import json
import sys

from recalltrace.decision.task_models import TaskResult, TaskStatus
from scripts import check_task_variability


class FakeOllamaProvider:
    def __init__(self, *, model: str, task_instructions: str) -> None:
        self.model = model

    def evaluate(self, request):
        version = request.evidence[0].content
        return TaskResult(
            request.task_id,
            TaskStatus.ANSWERED,
            "Yes" if version == "Python 3.11" else "No",
            "Checked the synthetic version rule.",
            ("project-python", "novalib-rule"),
            (),
            "fake",
        )


def test_live_variability_command_contract_without_ollama(
    monkeypatch, capsys,
) -> None:
    monkeypatch.setattr(
        check_task_variability, "OllamaTaskProvider", FakeOllamaProvider
    )
    monkeypatch.setattr(sys, "argv", ["check_task_variability", "--repetitions", "2"])

    assert check_task_variability.main() == 0
    output = json.loads(capsys.readouterr().out)
    assert output["memory_writes"] is False
    assert output["repetitions"] == 2
    assert output["control_varied"] is False
    assert output["conclusion"] == "consistent_difference"
    assert [trial["baseline"]["result"]["answer"] for trial in output["trials"]] == [
        "Yes", "Yes"
    ]
