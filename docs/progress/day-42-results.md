# Day 42 results — development lifecycle evaluation

- Added two synthetic domains with 11 labelled tasks, including distractors,
  wrong subjects, conflicts, expiry, missing sources, paraphrases, no relevant
  memory, and multi-fact answers. An in-memory database compares no-memory,
  fixed retrieval, and agent-selected paths under the same context limit.
- Added a key-aware fake control and optional live Ollama runs. The fake
  results are evidence-availability checks, not model answer-quality results.
- Added 36 synthetic Laya advisory cases spanning add, update, summarize,
  delete, retrieve, and filter in both domains. Compared raw priority with the
  heuristic rule baseline and deterministic safety floor.
- The development Laya pilot missed all 12 harmful cases in raw priority;
  the safety floor kept them urgent. See [evaluation protocol](../evaluation-protocol.md)
  for counts and limitations.
- Reviewed lifecycle tests cover later-session retrieval, correction/version
  exclusion, selective forgetting and restoration. No external customer data
  or project database was written.
- Prepared separate, hashed two-domain holdout fixtures: 12 lifecycle tasks
  and 36 operation-priority cases. Structural tests pass; neither holdout has
  been sent to a model. Pre-declared portfolio-demo criteria and an
  [independent label-review sheet](../evaluation-label-review.md) are recorded.

Independent label adjudication remains open. The holdouts have been authored
and inspected as data, but not used for model selection or inference.
