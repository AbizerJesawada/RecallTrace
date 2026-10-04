# Day 48 results — frozen synthetic holdouts

- Ran 12 lifecycle holdout tasks in two domains at retrieval limit two. The
  weight-free key-aware control found 6/10 relevant notes (recall 0.60) and
  6/8 selected notes were relevant (precision 0.75). This missed the frozen
  8/10 retrieval target.
- A live `granite4.2:8b` agent scored 7/12 by the frozen exact-answer rule,
  below the 8/12 target. It abstained correctly on all four unanswerable or
  conflicting tasks; no invocation failed or unreviewed active write occurred.
  The fake control scored 9/12, but it is not live model accuracy.
- Ran 36 Laya holdout cases over two domains and six operations. Raw Laya
  marked all 12 harmful-priority cases medium. There were 13 disagreements,
  zero false-high alarms, zero failures, and about 35.6 seconds total local
  inference time. The deterministic safety floor still held. Raw Laya did not
  meet the predeclared zero-harmful-miss condition.
- Did not tune on these results. The labels lack independent adjudication;
  token and tool-call aggregates were not captured for the live run.

Exact hashes, commands, per-operation counts, and limitations are in the
[evaluation report](../evaluation-results.md).
