# Day 30 — Reproducible local research demo

- Added `python -m scripts.run_research_demo`. By default it uses a
  deterministic fake task provider, needs no model weights, and previews a
  harmful, inconclusive, and clean case plus a three-trial no-change control.
- `--live-laya` optionally loads a local checkpoint to display its raw
  advisory priority next to the safety-floored priority. The task provider
  remains a fake, so this is not a live-agent accuracy experiment.
- The labelled-case evaluator is separate: `python -m scripts.evaluate_laya_review`.
  Run it from the project root with
  `RECALLTRACE_LAYA_MODEL_DIR` set to a downloaded checkpoint.

The user ran the weight-free demo locally. It reported `memory_writes: false`,
`harmful` → high, `inconclusive` → medium, and a clean case → medium because
Laya was not configured. Across three deterministic trials, baseline,
candidate, and control did not vary; the demo reported a consistent
difference. These are fake-provider outputs, not measured live-agent results.

This is a read-only research-prototype milestone. It does not include the
stored-memory bridge, persisted proposals, human approval/rollback flow, UI,
agent traces, or a release-ready evaluation. Those remain on the roadmap.
