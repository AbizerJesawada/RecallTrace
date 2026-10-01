import json
from pathlib import Path

import pytest

from recalltrace.decision.laya_eval import (
    evaluate_review_cases,
    load_review_cases,
    selection_key,
)
from recalltrace.decision.laya_review import LayaReviewAdvisor


DATASET = Path(__file__).resolve().parents[2] / "data/laya_review_cases.jsonl"


class FlagRunner:
    def predict(self, state: str, questions: dict) -> dict:
        flags = json.loads(state)
        if flags["introduced_wrong_answer_count"] or flags["candidate_check_failure_count"]:
            label = "high"
        elif flags["failed_attempt_count"] or flags["unknown_correctness_count"] or flags["warning_kinds"]:
            label = "medium"
        else:
            label = "low"
        return {"answers": {"review_priority": {
            "choice": label, "answer_confidence": 0.5,
        }}}


class AlwaysLowRunner:
    def predict(self, state: str, questions: dict) -> dict:
        return {"answers": {"review_priority": {
            "choice": "low", "answer_confidence": 0.99,
        }}}


def test_synthetic_dataset_has_balanced_frozen_splits() -> None:
    cases = load_review_cases(DATASET)
    assert len(cases) == 18
    assert len({case.case_id for case in cases}) == len(cases)
    for split in ("dev", "holdout"):
        assert {case.expected_priority for case in cases if case.split == split} == {
            "high", "medium", "low"
        }
        assert len([case for case in cases if case.split == split]) == 9


def test_confusion_matrix_and_harmful_low_misses() -> None:
    cases = load_review_cases(DATASET)
    dev = tuple(case for case in cases if case.split == "dev")
    perfect = evaluate_review_cases(dev, LayaReviewAdvisor(runner=FlagRunner()))
    low = evaluate_review_cases(dev, LayaReviewAdvisor(runner=AlwaysLowRunner()))

    assert perfect.correct_count == 9
    assert perfect.harmful_low_count == 0
    assert low.confusion["high"]["low"] == 3
    assert low.harmful_low_count == 3
    assert selection_key(perfect) < selection_key(low)


def test_dataset_rejects_wrong_label_and_duplicate_id(tmp_path: Path) -> None:
    row = json.loads(DATASET.read_text(encoding="utf-8").splitlines()[0])
    row["expected_priority"] = "low"
    path = tmp_path / "bad.jsonl"
    path.write_text(json.dumps(row), encoding="utf-8")
    with pytest.raises(ValueError, match="contradicts"):
        load_review_cases(path)

    row["expected_priority"] = "high"
    path.write_text(json.dumps(row) + "\n" + json.dumps(row), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        load_review_cases(path)
