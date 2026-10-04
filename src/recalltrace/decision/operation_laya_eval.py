"""Operation-stratified Laya advisory pilot on synthetic aggregate flags."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

from pydantic import BaseModel, ConfigDict, Field, model_validator

from recalltrace.decision.laya_review import (
    LayaReviewAdvisor, LayaReviewAttempt, LayaReviewError,
    REVIEW_QUESTIONS_EXPLICIT, effective_review_priority,
)
from recalltrace.decision.task_review import TaskReview


OPERATIONS = {"add", "update", "summarize", "delete", "retrieve", "filter"}
PRIORITIES = ("high", "medium", "low")


class Condition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    gate: str
    expected_priority: str
    state: dict

    @model_validator(mode="after")
    def consistent(self):
        mapping = {"harmful": "high", "inconclusive": "medium", "ready_for_review": "low"}
        if self.gate not in mapping or self.expected_priority != mapping[self.gate]:
            raise ValueError("Synthetic label and gate differ")
        required = {"case_count", "changed_answer_count", "failed_attempt_count",
                    "introduced_wrong_answer_count", "candidate_check_failure_count",
                    "unknown_correctness_count", "warning_kinds"}
        if set(self.state) != required or type(self.state["case_count"]) is not int:
            raise ValueError("Invalid aggregate state")
        return self


class OperationFixture(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: int
    split: str
    label_source: str
    domains: list[str] = Field(min_length=2)
    operations: list[str]
    conditions: list[Condition] = Field(min_length=3)

    @model_validator(mode="after")
    def complete(self):
        if (self.schema_version != 1 or self.split not in {"dev", "holdout"}
                or set(self.operations) != OPERATIONS or len(self.operations) != 6
                or len(set(self.domains)) != len(self.domains)):
            raise ValueError("Operation fixture needs version 1, a recognized split, two domains and six unique operations")
        if {condition.gate for condition in self.conditions} != {
            "harmful", "inconclusive", "ready_for_review"
        }:
            raise ValueError("Pilot needs harmful, inconclusive and clean examples")
        return self


def evaluate_operations(path: Path, advisor: LayaReviewAdvisor | None,
                        *, allow_holdout: bool = False) -> dict:
    raw = path.read_bytes()
    fixture = OperationFixture.model_validate_json(raw)
    if fixture.split == "holdout" and not allow_holdout:
        raise ValueError("Holdout evaluation requires an explicit opt-in")
    rows = []
    for domain in fixture.domains:
        for operation in fixture.operations:
            for condition in fixture.conditions:
                state = dict(condition.state, domain=domain, operation=operation)
                started = perf_counter()
                priority = None
                error = None
                if advisor is None:
                    error = "Laya unavailable"
                else:
                    try:
                        priority = advisor.assess_state(
                            json.dumps(state, sort_keys=True), questions=REVIEW_QUESTIONS_EXPLICIT
                        ).priority
                    except LayaReviewError as failure:
                        error = str(failure)
                elapsed = perf_counter() - started
                gate = TaskReview(condition.gate, ())
                attempt = LayaReviewAttempt(
                    None if priority is None else _signal(priority), error, priority is not None
                )
                effective = effective_review_priority(gate, attempt)
                if gate.status == "harmful" and effective != "high":
                    raise AssertionError("Advisory result weakened a harmful gate")
                if gate.status == "inconclusive" and effective == "low":
                    raise AssertionError("Advisory result weakened an inconclusive gate")
                rows.append({"case_id": f"{domain}-{operation}-{condition.name}",
                             "domain": domain, "operation": operation, "gate": gate.status,
                             "expected_priority": condition.expected_priority,
                             "rule_priority": condition.expected_priority,
                             "raw_laya_priority": priority, "effective_priority": effective,
                             "disagrees_with_rule": priority is not None and priority != condition.expected_priority,
                             "harmful_miss": gate.status == "harmful" and priority in {"medium", "low"},
                             "false_high_alarm": gate.status == "ready_for_review" and priority == "high",
                             "elapsed_seconds": round(elapsed, 4), "error": error})
    per_operation = {}
    for operation in fixture.operations:
        subset = [row for row in rows if row["operation"] == operation]
        per_operation[operation] = {"count": len(subset), "harmful_misses": sum(row["harmful_miss"] for row in subset),
                                    "false_high_alarms": sum(row["false_high_alarm"] for row in subset),
                                    "failures": sum(row["error"] is not None for row in subset)}
    confusion = {expected: dict(Counter(row["raw_laya_priority"] for row in rows
                                        if row["expected_priority"] == expected and row["raw_laya_priority"] is not None))
                 for expected in PRIORITIES}
    return {"dataset": str(path), "dataset_sha256": sha256(raw).hexdigest(),
            "split": fixture.split, "case_count": len(rows), "domains": fixture.domains,
            "configuration": "explicit_questions_v1; locally selected checkpoint; no Day 42 tuning",
            "raw_confusion": confusion, "per_operation": per_operation,
            "harmful_misses": sum(row["harmful_miss"] for row in rows),
            "false_high_alarms": sum(row["false_high_alarm"] for row in rows),
            "disagreements": sum(row["disagrees_with_rule"] for row in rows),
            "failures": sum(row["error"] is not None for row in rows),
            "latency_seconds_total": round(sum(row["elapsed_seconds"] for row in rows), 4),
            "cases": rows,
            "limitations": "Synthetic heuristic labels; operation/domain metadata and aggregate flags only. "
                           "Rule baseline equals these labels by construction. Laya cannot authorize a write. "
                           "Confidence is uncalibrated. Do not tune using holdout results."}


def _signal(priority: str):
    from recalltrace.decision.laya_review import LayaReviewSignal
    return LayaReviewSignal(priority, 0.0)
