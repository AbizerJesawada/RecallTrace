"""Evaluate local Laya question variants on dev, then one on holdout."""

import argparse
import json
import os
from dataclasses import asdict
from pathlib import Path

from recalltrace.decision.laya_eval import (
    evaluate_review_cases,
    load_review_cases,
    selection_key,
)
from recalltrace.decision.laya_review import (
    LayaReviewAdvisor,
    REVIEW_QUESTIONS,
    REVIEW_QUESTIONS_EXPLICIT,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset", type=Path, default=Path("data/laya_review_cases.jsonl")
    )
    parser.add_argument(
        "--model-dir", type=Path,
        default=Path(os.getenv("RECALLTRACE_LAYA_MODEL_DIR", "local_models/laya")),
    )
    parser.add_argument("--second-model-dir", type=Path)
    args = parser.parse_args()
    os.environ["HF_HUB_OFFLINE"] = "1"
    cases = load_review_cases(args.dataset)
    dev = tuple(case for case in cases if case.split == "dev")
    holdout = tuple(case for case in cases if case.split == "holdout")
    if not dev or not holdout:
        parser.error("Both dev and holdout cases are required.")

    model_dirs = [("primary", args.model_dir)]
    if args.second_model_dir is not None:
        model_dirs.append(("second", args.second_model_dir))
    for _, model_dir in model_dirs:
        if not model_dir.is_dir():
            parser.error(f"Local checkpoint directory was not found: {model_dir}")
    variants = (("baseline", REVIEW_QUESTIONS), ("explicit", REVIEW_QUESTIONS_EXPLICIT))
    evaluations = []
    for model_name, model_dir in model_dirs:
        advisor = LayaReviewAdvisor(model_path=model_dir)
        for question_name, questions in variants:
            result = evaluate_review_cases(dev, advisor, questions=questions)
            evaluations.append((model_name, question_name, advisor, questions, result))
    selected = min(evaluations, key=lambda entry: selection_key(entry[4]))
    if selected[4].failed_count == len(dev):
        parser.error("Every development-case Laya call failed; no setup was selected.")
    holdout_result = evaluate_review_cases(holdout, selected[2], questions=selected[3])
    print(json.dumps({
        "dataset": str(args.dataset),
        "synthetic_cases": len(cases),
        "dev": [
            {"model": model_name, "questions": question_name, **asdict(result)}
            for model_name, question_name, _, _, result in evaluations
        ],
        "selected_on_dev": {"model": selected[0], "questions": selected[1]},
        "holdout_selected_only": asdict(holdout_result),
        "limitations": (
            "Small synthetic flag-only dataset; labels reflect a documented "
            "heuristic, not independently observed human review outcomes. "
            "Laya confidence is not calibrated. No memory change was applied."
        ),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
