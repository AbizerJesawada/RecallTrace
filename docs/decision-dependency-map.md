# Decision Dependency Map

RecallTrace already asks a forward question: *if this memory changes, does the
decision change?* The Decision Dependency Map asks the inverse and more useful
debugging question:

> If this note were forgotten, which decisions would break?

This is the project's differentiating capability. It turns a retrieval trace
into an explicit, inspectable dependency graph between stored notes and the
decisions that rely on them.

## What it computes

For one decision, given the retrieved evidence, the analyzer removes notes one
at a time and re-runs the **same** decision provider:

| Output | Meaning |
| --- | --- |
| `load_bearing` | Notes whose removal changes the outcome (single points of failure). |
| `redundant` | Notes that can be removed without changing this outcome. |
| `sufficient_alone` | Single notes that reproduce the baseline on their own. |
| `minimal_supporting_sets` | The smallest evidence sets that still reproduce the baseline. |
| `fragility` | Fraction of retrieved notes that are load-bearing (`0.0`–`1.0`). |
| `blast_radius` | Across a suite, the cases each note would break if removed. |

Aggregating a suite inverts the relation into a blast radius: for every note,
the case IDs that depend on it. That is the "what do I lose if I forget this?"
view.

## Why it is different

- Most memory tools report *what was retrieved*. This reports *what the
  decision actually needs*.
- It works with the deterministic key-aware availability oracle, so it is exact
  and free in CI, and with live providers behind a combination budget.
- It makes redundancy visible. Two notes carrying the same fact show up as
  mutually redundant rather than as a hidden single point of failure.

## Honest limits

- With the availability oracle the result is exact but tautological: it reveals
  the labelled required set, not semantic understanding.
- With a live model the result is **stochastic**. Each ablation costs a model
  call, so `max_combinations` caps the search. A single run is not causal proof.
- Removing evidence one note at a time cannot detect interactions where two
  notes are only jointly harmful. The minimal-set search partially covers this,
  within the budget.
- This is a debugging aid, not a formal causal-inference method.

## Usage

CLI (deterministic, model-free):

```powershell
python -m scripts.analyze_dependencies --dataset data/evaluation/lifecycle_dev.json --case
```

The report includes per-case `load_bearing`, `redundant`, `sufficient_alone`,
`minimal_supporting_sets`, `fragility`, and the aggregate `blast_radius`.

HTTP endpoint (`POST /decision/dependencies`):

```json
{
  "query": "When was ORDER-003 delivered?",
  "subject": "ORDER-003",
  "as_of": "2026-09-25",
  "required_fact_keys": ["delivery-date"],
  "retrieval_limit": 5
}
```

The endpoint retrieves the current context, then ablates the retrieved notes
against a fact-key coverage oracle. It reports whether the baseline is covered,
which notes are load-bearing, and which are redundant. It is a
context-level analysis: it does not re-run retrieval for each subset.

## Tests

- `tests/unit/test_dependency.py` — minimal sets, redundancy, abstention,
  empty evidence, and the combination budget.
- `tests/api/test_dependencies_api.py` — load-bearing vs redundant duplicate
  notes, uncovered baselines, and match explanations.
