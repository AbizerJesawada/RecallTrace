"""Print a decision dependency map and memory blast radius for a fixture.

This is a deterministic, model-free analysis: it ablates retrieved notes against
the key-aware availability oracle, so it shows which labelled facts a decision
actually needs. It is a debugging aid, not a causal claim about a live model.
"""

import argparse
import json
from pathlib import Path

from recalltrace.decision.lifecycle_eval import evaluate_fixture


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("data/evaluation/lifecycle_dev.json"))
    parser.add_argument("--holdout", action="store_true",
                        help="Explicitly permit a holdout fixture; do not tune on its results")
    parser.add_argument("--retrieval-limit", type=int, default=5)
    parser.add_argument("--case-id", action="append", dest="case_ids")
    parser.add_argument("--case", action="store_true",
                        help="Include the full per-case ablation trace, not just the summary")
    args = parser.parse_args()

    report = evaluate_fixture(
        args.dataset,
        retrieval_limit=args.retrieval_limit,
        case_ids=set(args.case_ids) if args.case_ids else None,
        allow_holdout=args.holdout,
    )
    output = {
        "dataset": report["dataset"],
        "dataset_sha256": report["dataset_sha256"],
        "split": report["split"],
        "retrieval": report["retrieval"],
        "dependency": report["dependency"],
    }
    if args.case:
        output["cases"] = [
            {
                "case_id": case["case_id"],
                "domain": case["domain"],
                "retrieved_ids": case["retrieved_ids"],
                "dependencies": case["dependencies"],
            }
            for case in report["cases"]
        ]
    print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
