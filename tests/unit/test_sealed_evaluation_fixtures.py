"""Validate frozen holdout input without sending it to any model."""

from datetime import date
from hashlib import sha256
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
LIFECYCLE = ROOT / "data/evaluation/lifecycle_holdout.json"
LAYA = ROOT / "data/evaluation/laya_operations_holdout.json"


def test_lifecycle_holdout_is_separate_consistent_and_frozen():
    raw = LIFECYCLE.read_bytes()
    assert sha256(raw).hexdigest() == "5f9f82a45d29c015e8d2dcf94ab6c98c7499155b9efa82234509f4e1c58536b8"
    data = json.loads(raw)
    assert data["split"] == "holdout"
    assert {domain["domain"] for domain in data["domains"]} == {"travel", "maintenance"}
    seen_cases = set()
    relevant_instances = 0
    no_answer_cases = 0
    for domain in data["domains"]:
        memories = {item["id"]: item for item in domain["memories"]}
        assert len(memories) == len(domain["memories"])
        for case in domain["cases"]:
            assert case["id"] not in seen_cases
            seen_cases.add(case["id"])
            assert bool(case["relevant_ids"]) == (case["answer"] is not None)
            assert len(case["relevant_ids"]) == len(set(case["relevant_ids"]))
            relevant_instances += len(case["relevant_ids"])
            no_answer_cases += case["answer"] is None
            as_of = date.fromisoformat(case["as_of"])
            for evidence_id in case["relevant_ids"]:
                item = memories[evidence_id]
                assert item["subject"] == case["subject"]
                assert item.get("source_available", True)
                assert item.get("valid_from") is None or date.fromisoformat(item["valid_from"]) <= as_of
                assert item.get("valid_to") is None or as_of <= date.fromisoformat(item["valid_to"])
    assert len(seen_cases) == 12
    assert relevant_instances == 10
    assert no_answer_cases == 4


def test_laya_holdout_has_all_operations_and_safety_labels_without_model_call():
    raw = LAYA.read_bytes()
    assert sha256(raw).hexdigest() == "3a42ab016821bb108d33edfc515c91fd5f0dcd756e1f23d8e084989617727938"
    data = json.loads(raw)
    assert data["split"] == "holdout"
    assert set(data["domains"]) == {"travel", "maintenance"}
    assert set(data["operations"]) == {"add", "update", "summarize", "delete", "retrieve", "filter"}
    assert len(data["domains"]) * len(data["operations"]) * len(data["conditions"]) == 36
    expected = {"harmful": "high", "inconclusive": "medium", "ready_for_review": "low"}
    assert {row["gate"] for row in data["conditions"]} == set(expected)
    for condition in data["conditions"]:
        assert condition["expected_priority"] == expected[condition["gate"]]
