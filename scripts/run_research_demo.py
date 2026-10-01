"""Read-only Days 27-30 demo; fake task answers by default."""

import argparse
import json
import os
from pathlib import Path

from recalltrace.decision.laya_review import (
    LayaReviewAdvisor,
    effective_review_priority,
    try_laya_review,
)
from recalltrace.decision.task_memory_change import TaskMemoryChange
from recalltrace.decision.task_models import TaskEvidence, TaskRequest
from recalltrace.decision.task_variability import run_task_variability_test
from scripts.check_laya_review import DemoProvider, make_suite


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live-laya", action="store_true",
        help="Use the local checkpoint; default demo is deterministic and weight-free.",
    )
    args = parser.parse_args()
    advisor = None
    if args.live_laya:
        model_dir = os.getenv("RECALLTRACE_LAYA_MODEL_DIR")
        if not model_dir:
            parser.error("Set RECALLTRACE_LAYA_MODEL_DIR for --live-laya.")
        os.environ["HF_HUB_OFFLINE"] = "1"
        advisor = LayaReviewAdvisor(model_path=Path(model_dir))

    cases = (
        ("harmful", "No", True),
        ("inconclusive", "No", False),
        ("clean", "Yes", True),
    )
    reviews = []
    for name, candidate, labelled in cases:
        suite = make_suite(name=name, candidate=candidate, labelled=labelled)
        attempt = try_laya_review(suite, advisor)
        reviews.append({
            "case": name,
            "gate": suite.review.status,
            "raw_laya_priority": (
                attempt.signal.priority if attempt.signal else None
            ),
            "effective_review_priority": effective_review_priority(
                suite.review, attempt
            ),
            "laya_error": attempt.error,
        })

    variability = run_task_variability_test(
        request=TaskRequest(
            "variability-control", "What is the demo answer?",
            (TaskEvidence("demo-memory", "Answer: Yes", "memory"),),
        ),
        change=TaskMemoryChange("update", "demo-memory", "Answer: No"),
        provider=DemoProvider(),
        repetitions=3,
    )
    print(json.dumps({
        "mode": "local_laya_with_fake_task_provider" if args.live_laya else "weight_free_fake_provider",
        "memory_writes": False,
        "review_cases": reviews,
        "variability": {
            "repetitions": len(variability.trials),
            "baseline_varied": variability.baseline_varied,
            "candidate_varied": variability.candidate_varied,
            "control_varied": variability.control_varied,
            "conclusion": variability.conclusion,
        },
        "limitations": (
            "The task provider is a deterministic fake. The optional Laya "
            "signal is experimental. This demo is not a live-agent accuracy study."
        ),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
