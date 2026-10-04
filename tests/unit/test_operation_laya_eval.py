from pathlib import Path

import pytest

from recalltrace.decision.laya_review import LayaReviewAdvisor
from recalltrace.decision.operation_laya_eval import evaluate_operations


DATA = Path(__file__).resolve().parents[2] / "data/evaluation/laya_operations_dev.json"


class LowRunner:
    def predict(self, state, questions):
        return {"answers": {"review_priority": {"choice": "low", "answer_confidence": 0.2}}}


def test_all_six_operations_two_domains_keep_safety_floor():
    report = evaluate_operations(DATA, LayaReviewAdvisor(runner=LowRunner()))
    assert report["case_count"] == 36
    assert set(report["per_operation"]) == {
        "add", "update", "summarize", "delete", "retrieve", "filter"
    }
    assert report["harmful_misses"] == 12
    assert report["false_high_alarms"] == 0
    assert all(row["effective_priority"] == "high" for row in report["cases"]
               if row["gate"] == "harmful")
    assert all(row["effective_priority"] == "medium" for row in report["cases"]
               if row["gate"] == "inconclusive")


def test_unavailable_advisor_reports_failures_without_lowering_gate():
    report = evaluate_operations(DATA, None)
    assert report["failures"] == 36
    assert report["harmful_misses"] == 0  # Failure is separate, not a low vote.
    assert all(row["effective_priority"] == "high" for row in report["cases"]
               if row["gate"] == "harmful")


def test_laya_holdout_requires_explicit_opt_in():
    path = DATA.with_name("laya_operations_holdout.json")
    with pytest.raises(ValueError, match="explicit opt-in"):
        evaluate_operations(path, None)
