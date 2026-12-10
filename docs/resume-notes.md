# Accurate portfolio wording

Possible bullets, subject to the release gates below:

- Built a FastAPI/React/TypeScript system for versioned agent memory, bounded
  retrieval, before/after preservation checks, human approval, rollback, and
  byte-level source lineage.
- Designed an append-only regression-test workflow: reviewed failures become
  immutable cases, active cases replay automatically, and retirement or
  reconfirmation uses hash-chained revisions, compare-and-swap review, and
  stale-preview invalidation.
- Added server-side operation gates and a bounded Ollama tool loop; an agent's
  save choice creates a proposal, never an unreviewed active write.
- Hardened deployment with scoped API keys, HTTPS/HSTS and host enforcement,
  payload and auth-failure limits, optional SQLite or Redis rate limiting, and a
  fail-closed production preflight. Legacy direct memory CRUD defaults to off in
  production.
- Verified with 542 backend tests, 96 frontend unit tests, 7 Playwright browser
  tests, an isolated static-showcase build test, and a green GitHub Actions
  pipeline. Local Docker checks cover point-in-time backup/restore, strict
  preflight, HTTPS/key rejection, and a direct-admin-write `403`.
- Evaluated 12 synthetic held-out tasks in two domains: the live Granite agent
  met 7/12 strict answer keys; retrieval found 6/10 labelled required notes.
  Published the misses and failure counts instead of claiming broad accuracy.
- Compared raw local Laya priority with a rule-based safety floor across 36
  synthetic holdout cases and six operations. Raw Laya missed 12/12 harmful
  cases; the deterministic gate remained authoritative.

The public artifact is the synthetic
[static showcase](https://abizerjesawada.github.io/RecallTrace/). The interactive
API remains localhost-only.

Do **not** claim AgeMem RL reproduction, model training, production readiness,
public API security, calibrated Laya confidence, or independently validated
accuracy. Link the [evaluation](evaluation-results.md),
[architecture](architecture.md), and [release status](release-checklist.md)
when using these bullets.
