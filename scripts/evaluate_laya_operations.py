"""Run synthetic six-operation Laya cases; no active memory writes."""

import argparse
import json
import os
from pathlib import Path

from recalltrace.decision.laya_review import LayaReviewAdvisor
from recalltrace.decision.operation_laya_eval import evaluate_operations


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("data/evaluation/laya_operations_dev.json"))
    parser.add_argument("--model-dir", type=Path, default=Path("local_models/laya-general"))
    parser.add_argument("--without-model", action="store_true")
    parser.add_argument("--holdout", action="store_true",
                        help="Explicitly permit a holdout fixture; do not tune on its results")
    args = parser.parse_args()
    os.environ["HF_HUB_OFFLINE"] = "1"
    if not args.without_model and not args.model_dir.is_dir():
        parser.error(f"Laya checkpoint is unavailable: {args.model_dir}")
    advisor = None if args.without_model else LayaReviewAdvisor(model_path=args.model_dir)
    print(json.dumps(evaluate_operations(args.dataset, advisor, allow_holdout=args.holdout), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
