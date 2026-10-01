# Day 28 — Review-priority comparison and safety floor

- Added baseline and explicit question variants. The
  `python -m scripts.evaluate_laya_review` command evaluates both on development cases, selects
  one by harmful-as-low misses, call failures, then other errors, and evaluates
  that one setup once on held-out cases. `--second-model-dir` optionally
  compares a second *already downloaded* checkpoint.
- Added `effective_review_priority` beside the raw Laya response. The
  deterministic `harmful` gate always yields high priority; `inconclusive`
  cannot be lowered below medium. A missing Laya signal defaults to medium
  unless the gate is harmful.
- The raw Laya signal remains visible. Neither signal grants approval or writes
  memory. Confidence is not used as a threshold.

The user first ran the typed-decisions checkpoint on both development
wordings and the selected baseline wording on held-out cases. They then
downloaded the general English checkpoint and reran the comparison with both
checkpoints:

| Checkpoint, split, wording | Correct labels | High cases called low | Failed calls |
| --- | ---: | ---: | ---: |
| Typed-decisions, development, baseline | 3/9 | 3/3 | 0 |
| Typed-decisions, development, explicit | 3/9 | 3/3 | 0 |
| General English, development, baseline | 3/9 | 3/3 | 0 |
| General English, development, explicit | 4/9 | 1/3 | 0 |
| Typed-decisions, first holdout run, baseline | 4/9 | 2/3 | 0 |
| General English, second holdout run, explicit | 4/9 | 1/3 | 0 |

The second run selected general English + explicit wording from development
cases because it had fewer high-as-low misses. On holdout it still returned
`medium` for two high cases and `low` for one; none were labelled `high`.
The checkpoint printed its known temperature warning. The three-option review
question does not itself show that the warned 11+-choice entry affected this
run, but confidence is uncalibrated for RecallTrace. Neither raw setup is a
reliable urgent-review detector on this tiny synthetic set. The deterministic
safety floor remains necessary.

The first holdout results were already seen before the second checkpoint was
tested. The second holdout result is therefore **exploratory**, not a fresh
untouched validation. These labels are synthetic heuristics, not independent
human judgments; the numbers must not be presented as deployment accuracy.
