import json
import sys

from scripts import run_research_demo


def test_default_demo_is_weight_free_and_read_only(
    monkeypatch, capsys,
) -> None:
    monkeypatch.setattr(sys, "argv", ["run_research_demo"])
    assert run_research_demo.main() == 0
    output = json.loads(capsys.readouterr().out)
    assert output["mode"] == "weight_free_fake_provider"
    assert output["memory_writes"] is False
    assert [item["gate"] for item in output["review_cases"]] == [
        "harmful", "inconclusive", "ready_for_review"
    ]
    assert output["review_cases"][0]["effective_review_priority"] == "high"
    assert output["variability"]["conclusion"] == "consistent_difference"
    assert output["variability"]["control_varied"] is False
