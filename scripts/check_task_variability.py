"""Run repeated, read-only memory previews with a real local Ollama model."""

import argparse
import json
from dataclasses import asdict

from recalltrace.decision.ollama_task_provider import (
    DEFAULT_TASK_MODEL,
    OllamaTaskProvider,
)
from recalltrace.decision.task_memory_change import TaskMemoryChange
from recalltrace.decision.task_models import TaskEvidence, TaskRequest
from recalltrace.decision.task_variability import run_task_variability_test


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_TASK_MODEL)
    parser.add_argument("--repetitions", type=int, default=3)
    args = parser.parse_args()

    request = TaskRequest(
        task_id="software-version-control",
        question="Can this project use NovaLib 5? Answer Yes or No only.",
        evidence=(
            TaskEvidence("project-python", "Python 3.11", "memory"),
            TaskEvidence(
                "novalib-rule", "NovaLib 5 requires Python 3.11 or later.", "fact"
            ),
        ),
    )
    provider = OllamaTaskProvider(
        model=args.model,
        task_instructions=(
            "For this synthetic compatibility task, answer exactly Yes or No. "
            "The project version and requirement are the only relevant facts."
        ),
    )
    report = run_task_variability_test(
        request=request,
        change=TaskMemoryChange("update", "project-python", "Python 3.9"),
        provider=provider,
        repetitions=args.repetitions,
    )
    print(json.dumps({
        "model": args.model,
        "task_id": report.task_id,
        "repetitions": len(report.trials),
        "baseline_varied": report.baseline_varied,
        "candidate_varied": report.candidate_varied,
        "control_varied": report.control_varied,
        "consistent_difference": report.consistent_difference,
        "conclusion": report.conclusion,
        "trials": [asdict(trial) for trial in report.trials],
        "memory_writes": False,
        "limitations": (
            "One synthetic task and a small number of calls do not establish "
            "reliability or causality. Exact answer text is compared."
        ),
    }, indent=2, default=str))
    return 0 if report.conclusion not in {
        "inconclusive_failure", "inconclusive_variation"
    } else 2


if __name__ == "__main__":
    raise SystemExit(main())
