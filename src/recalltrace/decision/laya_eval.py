"""Small, explicitly synthetic evaluation of Laya review-priority labels."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from recalltrace.decision.laya_review import (
    LayaReviewAdvisor,
    LayaReviewError,
)

Priority = Literal["high", "medium", "low"]
Split = Literal["dev", "holdout"]
PRIORITIES: tuple[Priority, ...] = ("high", "medium", "low")
STATE_COUNTS = (
    "case_count",
    "changed_answer_count",
    "failed_attempt_count",
    "introduced_wrong_answer_count",
    "candidate_check_failure_count",
    "unknown_correctness_count",
)


@dataclass(frozen=True, slots=True)
class LabelledReviewCase:
    case_id: str
    split: Split
    expected_priority: Priority
    state: dict

    def state_json(self) -> str:
        return json.dumps(self.state, sort_keys=True)


@dataclass(frozen=True, slots=True)
class ReviewEvaluation:
    case_count: int
    confusion: dict[str, dict[str, int]]
    failed_case_ids: tuple[str, ...]
    harmful_as_low_case_ids: tuple[str, ...]
    correct_count: int

    @property
    def harmful_low_count(self) -> int:
        return len(self.harmful_as_low_case_ids)

    @property
    def failed_count(self) -> int:
        return len(self.failed_case_ids)

    @property
    def incorrect_count(self) -> int:
        return self.case_count - self.correct_count - self.failed_count


def selection_key(evaluation: ReviewEvaluation) -> tuple[int, int, int]:
    """Prioritize harmful misses, then failed calls, then other errors."""

    return (
        evaluation.harmful_low_count,
        evaluation.failed_count,
        evaluation.incorrect_count,
    )


def load_review_cases(path: Path) -> tuple[LabelledReviewCase, ...]:
    """Reject malformed labels and implausible aggregate flags."""

    cases: list[LabelledReviewCase] = []
    seen: set[str] = set()
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            if not isinstance(row, dict) or set(row) != {
                "case_id", "split", "expected_priority", "state"
            }:
                raise ValueError("unexpected case fields")
            case_id = row["case_id"]
            split = row["split"]
            label = row["expected_priority"]
            state = row["state"]
            if not isinstance(case_id, str) or not case_id.strip() or case_id in seen:
                raise ValueError("duplicate or empty case ID")
            if split not in ("dev", "holdout") or label not in PRIORITIES:
                raise ValueError("invalid split or label")
            if not isinstance(state, dict) or set(state) != set(STATE_COUNTS) | {"warning_kinds"}:
                raise ValueError("invalid state fields")
            if any(type(state[name]) is not int or state[name] < 0 for name in STATE_COUNTS):
                raise ValueError("invalid state count")
            count = state["case_count"]
            if count < 1 or any(state[name] > count for name in STATE_COUNTS[1:]):
                raise ValueError("state count exceeds case_count")
            warnings = state["warning_kinds"]
            if not isinstance(warnings, list) or any(
                not isinstance(item, str) or not item.strip() for item in warnings
            ):
                raise ValueError("invalid warnings")
            if state["introduced_wrong_answer_count"] or state["candidate_check_failure_count"]:
                expected = "high"
            elif state["failed_attempt_count"] or state["unknown_correctness_count"] or warnings:
                expected = "medium"
            else:
                expected = "low"
            if label != expected:
                raise ValueError("label contradicts documented synthetic rule")
        except (TypeError, KeyError, ValueError, json.JSONDecodeError) as error:
            raise ValueError(f"Invalid review case on line {line_number}: {error}") from error
        seen.add(case_id)
        cases.append(LabelledReviewCase(case_id, split, label, state))
    if not cases:
        raise ValueError("Review dataset is empty")
    return tuple(cases)


def evaluate_review_cases(
    cases: tuple[LabelledReviewCase, ...],
    advisor: LayaReviewAdvisor,
    *,
    questions: dict | None = None,
) -> ReviewEvaluation:
    """Failures are counted separately; they never become low-priority votes."""

    confusion = {expected: {actual: 0 for actual in PRIORITIES} for expected in PRIORITIES}
    failures: list[str] = []
    harmful_low: list[str] = []
    correct = 0
    for case in cases:
        try:
            signal = advisor.assess_state(case.state_json(), questions=questions)
        except LayaReviewError:
            failures.append(case.case_id)
            continue
        confusion[case.expected_priority][signal.priority] += 1
        correct += signal.priority == case.expected_priority
        if case.expected_priority == "high" and signal.priority == "low":
            harmful_low.append(case.case_id)
    return ReviewEvaluation(
        len(cases), confusion, tuple(failures), tuple(harmful_low), correct
    )
