# Accurate portfolio wording

Possible bullets, subject to the release gates below:

- Built a local FastAPI/React prototype for versioned agent memory, bounded
  retrieval, before/after preservation checks, human approval, and rollback.
- Added server-side operation gates and a bounded Ollama tool loop; an agent's
  save choice creates a proposal, never an unreviewed active write.
- Evaluated 12 synthetic held-out tasks in two domains: the live Granite agent
  met 7/12 strict answer keys; retrieval found 6/10 labelled required notes.
  Published the misses and failure counts instead of claiming broad accuracy.
- Compared raw local Laya priority with a rule-based safety floor across 36
  synthetic holdout cases and six operations. Raw Laya missed 12/12 harmful
  cases; the deterministic gate remained authoritative.
- Tested the static showcase and local review workflow in Chromium, including
  keyboard navigation, mobile layout, API outage recovery, blocking, and
  rollback. A manual screen-reader result and remote CI are still pending.

Do **not** claim AgeMem RL reproduction, model training, production readiness,
public API security, calibrated Laya confidence, or independently validated
accuracy. Link the [evaluation](evaluation-results.md),
[architecture](architecture.md), and [release status](release-checklist.md)
when using these bullets.
