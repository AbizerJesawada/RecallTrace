"""Causal memory ablation: which notes is a decision actually load-bearing on?

RecallTrace already asks whether a proposed memory change alters a decision.
This module asks the converse question, which is the novel part:

* remove notes one at a time and re-run the same decision provider;
* report which notes are **load-bearing** (their removal changes the outcome);
* which are **redundant** for this decision;
* the **smallest sufficient set** of notes that reproduces the baseline;
* a **fragility** ratio, and a per-memory **blast radius** across a suite.

For the deterministic availability oracle the result is exact and free. For a
live model it is stochastic and costs one model call per ablation, so callers
must bound ``max_combinations`` and should not treat a single run as causal
proof. This is a debugging aid, not a formal causal-inference claim.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from typing import Callable, Sequence

from recalltrace.decision.task_models import TaskEvidence, TaskRequest, TaskResult

Outcome = tuple[str, str | None]


def _outcome(result: TaskResult) -> Outcome:
    return (result.status.value, (result.answer or "").strip().casefold().rstrip("."))


@dataclass(frozen=True, slots=True)
class Ablation:
    """One evidence set that was removed and the outcome it produced."""

    removed: tuple[str, ...]
    outcome: Outcome
    changed: bool


@dataclass(frozen=True, slots=True)
class DependencyMap:
    """Per-decision dependency report."""

    task_id: str
    baseline: Outcome
    evidence_ids: tuple[str, ...]
    load_bearing: tuple[str, ...]
    redundant: tuple[str, ...]
    sufficient_alone: tuple[str, ...]
    minimal_supporting_sets: tuple[tuple[str, ...], ...]
    fragility: float
    ablations: tuple[Ablation, ...]
    combinations_evaluated: int
    truncated: bool

    def as_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "baseline": {"status": self.baseline[0], "answer": self.baseline[1]},
            "evidence_ids": list(self.evidence_ids),
            "load_bearing": list(self.load_bearing),
            "redundant": list(self.redundant),
            "sufficient_alone": list(self.sufficient_alone),
            "minimal_supporting_sets": [list(item) for item in self.minimal_supporting_sets],
            "fragility": round(self.fragility, 4),
            "combinations_evaluated": self.combinations_evaluated,
            "truncated": self.truncated,
            "ablations": [
                {
                    "removed": list(item.removed),
                    "outcome": {"status": item.outcome[0], "answer": item.outcome[1]},
                    "changed": item.changed,
                }
                for item in self.ablations
            ],
        }


def analyze_dependencies(
    task_id: str,
    evidence: Sequence[TaskEvidence],
    evaluate: Callable[[tuple[TaskEvidence, ...]], TaskResult],
    *,
    max_combinations: int = 256,
) -> DependencyMap:
    """Ablate evidence and report which notes the decision depends on.

    ``evaluate`` must be a deterministic function of the evidence for the result
    to be meaningful. Each call may hit a model, so ``max_combinations`` caps the
    combination search used to find a minimal sufficient set; the mandatory
    single-note ablations always run (``n + 1`` calls before the search). When
    the cap is reached the report is marked ``truncated``.
    """

    evidence = tuple(evidence)
    ids = tuple(item.evidence_id for item in evidence)
    combinations_evaluated = 1
    truncated = False
    baseline = _outcome(evaluate(evidence))

    ablations: list[Ablation] = []
    load_bearing: list[str] = []
    redundant: list[str] = []
    for item in evidence:
        subset = tuple(other for other in evidence if other.evidence_id != item.evidence_id)
        outcome = _outcome(evaluate(subset))
        combinations_evaluated += 1
        changed = outcome != baseline
        ablations.append(Ablation((item.evidence_id,), outcome, changed))
        (load_bearing if changed else redundant).append(item.evidence_id)

    # The empty set matters for abstention decisions: if a decision to abstain
    # does not need any retrieved note, that is the honest minimal support.
    minimal_supporting_sets: list[tuple[str, ...]] = []
    if _outcome(evaluate(())) == baseline:
        minimal_supporting_sets = [()]
    else:
        combinations_evaluated += 1
        for size in range(1, len(ids) + 1):
            found_at_size: list[tuple[str, ...]] = []
            for combination in combinations(ids, size):
                if combinations_evaluated >= max_combinations:
                    truncated = True
                    break
                subset = tuple(item for item in evidence if item.evidence_id in combination)
                combinations_evaluated += 1
                if _outcome(evaluate(subset)) == baseline:
                    found_at_size.append(combination)
            if found_at_size:
                minimal_supporting_sets = found_at_size
                break
            if truncated:
                break

    sufficient_alone = tuple(item[0] for item in minimal_supporting_sets if len(item) == 1)
    fragility = len(load_bearing) / len(ids) if ids else 0.0
    return DependencyMap(
        task_id=task_id,
        baseline=baseline,
        evidence_ids=ids,
        load_bearing=tuple(load_bearing),
        redundant=tuple(redundant),
        sufficient_alone=sufficient_alone,
        minimal_supporting_sets=tuple(minimal_supporting_sets),
        fragility=fragility,
        ablations=tuple(ablations),
        combinations_evaluated=combinations_evaluated,
        truncated=truncated,
    )


def summarize_dependencies(maps: Sequence[DependencyMap]) -> dict:
    """Aggregate per-case maps into a blast-radius view.

    ``blast_radius`` inverts the relation: for each note, which case IDs would
    change if it were removed. That is the "if I forget this, what breaks?" view.
    """

    blast_radius: dict[str, list[str]] = {}
    fragile_cases: list[str] = []
    load_bearing_total = 0
    redundant_total = 0
    for dependency in maps:
        load_bearing_total += len(dependency.load_bearing)
        redundant_total += len(dependency.redundant)
        if dependency.evidence_ids and dependency.fragility == 1.0:
            fragile_cases.append(dependency.task_id)
        for memory_id in dependency.load_bearing:
            blast_radius.setdefault(memory_id, []).append(dependency.task_id)
    return {
        "cases_analyzed": len(maps),
        "load_bearing_notes": load_bearing_total,
        "redundant_notes": redundant_total,
        "fragile_case_ids": fragile_cases,
        "blast_radius": {key: sorted(value) for key, value in sorted(blast_radius.items())},
    }
