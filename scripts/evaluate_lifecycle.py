"""Run frozen lifecycle cases; live Ollama and holdout use are opt-in."""

import argparse
import json
from pathlib import Path

from recalltrace.decision.lifecycle_eval import evaluate_fixture


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("data/evaluation/lifecycle_dev.json"))
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--holdout", action="store_true",
                        help="Explicitly permit a holdout fixture; do not tune on its results")
    parser.add_argument("--model", default="granite4.2:8b")
    parser.add_argument("--case-limit", type=int)
    parser.add_argument("--retrieval-limit", type=int, default=2)
    parser.add_argument("--case-id", action="append", dest="case_ids")
    args = parser.parse_args()
    print(json.dumps(evaluate_fixture(args.dataset, live=args.live, model=args.model,
                                      case_limit=args.case_limit,
                                      retrieval_limit=args.retrieval_limit,
                                      case_ids=set(args.case_ids) if args.case_ids else None,
                                      allow_holdout=args.holdout), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
