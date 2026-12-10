# RecallTrace

**Decision-preservation tests for AI-agent memory.** Preview a memory change, compare the agent's decision before and after, and require human review before activating it.

[![Quality checks](https://github.com/AbizerJesawada/RecallTrace/actions/workflows/backend.yml/badge.svg)](https://github.com/AbizerJesawada/RecallTrace/actions/workflows/backend.yml)
[![Static showcase](https://github.com/AbizerJesawada/RecallTrace/actions/workflows/pages.yml/badge.svg)](https://github.com/AbizerJesawada/RecallTrace/actions/workflows/pages.yml)
[![Release](https://img.shields.io/github/v/release/AbizerJesawada/RecallTrace)](https://github.com/AbizerJesawada/RecallTrace/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

[Live static showcase](https://abizerjesawada.github.io/RecallTrace/) |
[Case study](docs/case-study.md) |
[Architecture](docs/architecture.md) |
[Security](docs/security.md) |
[Evaluation results](docs/evaluation-results.md) |
[Release audit](docs/release-checklist.md)

![RecallTrace synthetic showcase walkthrough](docs/videos/showcase-walkthrough.gif)

[Desktop screenshot](docs/screenshots/showcase-desktop.png) |
[Mobile screenshot](docs/screenshots/showcase-mobile.png) |
[Recorded walkthrough](docs/videos/showcase-walkthrough.webm)

## What it does

- Versions add, update, summarize, retrieve, filter, and forget operations over SQLite.
- Runs before/after preservation tests with answer keys, checks, and no-change controls.
- Requires human review before activating a memory change; approval and rollback are audited.
- Captures reviewed failures as reusable regression tests with append-only retirement and reconfirmation history.
- Includes a bounded Ollama agent, but model output never authorizes a write.
- Adds optional API-key scopes, HTTPS/HSTS, host and payload limits, shared rate limiting, and fail-closed production preflight.

## Why it matters

An AI agent can silently lose a decision-critical fact when it rewrites, summarizes, filters, or forgets memory. RecallTrace treats a memory edit like a code change: preview it, test it, review it, version it, and roll it back if needed.

## Architecture

```mermaid
flowchart LR
  UI[React review workspace] --> API[FastAPI / SQLAlchemy]
  API --> DB[(SQLite WAL)]
  API --> Tests[Preservation and regression runner]
  Tests --> Provider[Synthetic or Ollama provider]
  Tests --> Review[Human review gate]
  Review --> DB
  API --> Ops[Preflight, backups, health]
```

## Project status

RecallTrace is a **portfolio and research prototype**, not a production service. The static showcase is public-safe and synthetic; the interactive review API is designed for localhost and synthetic data. Accepted production gaps are tracked in the [production roadmap](docs/production-roadmap.md): real identity/OIDC, live-database encryption at rest, a retention/purge policy, managed Redis failover, hands-on screen-reader testing, independent evaluation-label adjudication, and an observed public API deployment. See the [release audit](docs/release-checklist.md) and [security guide](docs/security.md).

## Quickstart

### Static showcase

From `frontend/` with Node 22.12+:

```powershell
npm ci
npm run build:showcase
npm run preview:showcase
```

Open `http://127.0.0.1:4173/`. The isolated build is in `frontend/dist-showcase/`; it makes no API or model calls and is the artifact deployed to GitHub Pages.

> **Deployment:** the **Deploy static showcase** workflow publishes the isolated build to the `gh-pages` branch, which GitHub Pages serves, and uploads a downloadable `static-showcase` artifact.

### Interactive local review

From the repository root with Python 3.11+ and Node 22.12+:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m scripts.run_local_demo --database data/demo-local-01.db --serve
```

In a second terminal:

```powershell
npm run dev --prefix frontend
```

Open `http://127.0.0.1:5173`. The API binds to `127.0.0.1:8000`; the UI proxies `/api` to it. The seed creates clean, harmful, and unknown pending proposals. Keep both ports on localhost.

## Verified results

| Check | Result |
| --- | --- |
| Backend | **542 tests** passed |
| Frontend | **96 unit tests** and **7 Playwright browser tests** passed |
| Static showcase | Isolated build and browser/WCAG test passed |
| CI | GitHub Actions pipeline green |
| Backend checks | Ruff, targeted mypy, pip check, pip-audit |
| Frontend checks | Prettier, TypeScript build, npm audit |
| Deployment smoke test | Docker build, strict preflight, HTTPS/key rejection, direct-admin-write 403 |

Evaluation results are synthetic and development-only. The fresh v4 retrieval holdout reached precision 0.722 / recall 1.000 with the deterministic oracle; the live agent reached 16/19 after an explicit value-only output contract. Laya's raw advisory priority missed all 12 labelled harmful-priority holdout cases, so it remains optional and cannot weaken the deterministic gate. See [evaluation results](docs/evaluation-results.md).

## Repository map

| Area | Where |
| --- | --- |
| Case study | [docs/case-study.md](docs/case-study.md) |
| Production roadmap | [docs/production-roadmap.md](docs/production-roadmap.md) |
| Regression workflow | [docs/regression-tests.md](docs/regression-tests.md) |
| Decision Dependency Map | [docs/decision-dependency-map.md](docs/decision-dependency-map.md) |
| Security model | [docs/security.md](docs/security.md) |
| Deployment and operations | [docs/deployment.md](docs/deployment.md) |
| Local setup | [docs/setup-demo.md](docs/setup-demo.md) |
| Review UI | [docs/review-ui.md](docs/review-ui.md) |
| Project history | [docs/progress/](docs/progress/) |

## Failure → Regression Test

Capture a reviewed failure as a human-confirmed reusable preservation test.
Future proposals affecting its stored memories automatically rerun it against
current versions; new relevant tests invalidate older pending previews. The
interactive review UI records the expected answer and source lineage explicitly.
Saved tests now support **audited retirement and reconfirmation**: immutable
revision history, current-evidence review, and stale-preview checks even across
retirement/reactivation. Active memory is not changed by these lifecycle actions.
This is the foundation for PromiseGuard, not automatic commitment extraction.
See the [regression workflow and limitations](docs/regression-tests.md).

## Core question

Can an AI agent change its memory without losing the information
needed to make correct decisions?

## Demo

The first version uses a fictional customer-support agent for an
online shop.

The agent evaluates return requests using:

- Order information
- Current and historical return policies
- Long-term memory
- Short-term context
- Structured memory tools

RecallTrace demonstrates three memory failures:

1. A summary loses an important policy exception.
2. Active context continues using an outdated policy.
3. Forgetting an order fact makes a decision impossible.

## Signature feature

Decision Preservation Tests compare the agent's behavior before and
after a proposed memory change.

With suitable answer keys or checks, current preservation reports can show:

- Decisions that remain correct
- Decisions that become incorrect
- Missing information
- Regressions introduced by a repair

New stored-proposal attempt metrics and agent traces record available model
tokens, tool calls, and latency. Model cost is not measured; older reports do
not gain these fields retroactively.

## Memory operations

Inspired by the AgeMem research paper, RecallTrace currently supports:

- Add long-term memory
- Update long-term memory
- Reversibly forget and restore long-term memory
- Consolidate several notes into a tested summary
- Summarizing active context
- Filtering active context

The stored-memory review workflow can retrieve a specified active version
into a tested context snapshot or filter it out. A separate bounded agent now
selects lexical retrieval, remember/propose, answer, or skip tools. Its saves
still require human-reviewed proposals and caller-supplied test cases.

Research paper:

https://arxiv.org/abs/2601.01885

RecallTrace adapts the memory-tool concept. The initial version does
not reproduce AgeMem's reinforcement-learning training method.

## Technology stack

### Frontend (local review workspace)

- React
- TypeScript
- Vite

### Backend

- Python 3.11 or later
- FastAPI
- Pydantic
- SQLAlchemy

### Data storage

- SQLite

### Local AI model

- Ollama
- Granite 4.2 8B as the default decision model
- Qwen3.5 4B for experimental comparisons
- Optional local Laya checkpoint for advisory review priority
- Local GPU inference

### Agent system (local experimental workflow)

- Bounded Ollama tool-choice loop with validated server-side tools
- Provider-independent model adapter
- AgeMem-inspired memory operations

### Testing

- pytest
- Vitest and Testing Library for frontend component tests
- Playwright Chromium and axe-core for synthetic local browser checks

### Development

- Git
- GitHub
- Visual Studio Code

## Current status

### Day 55 - Deployment path and operational preflight

- Added a **non-root container image** (`Dockerfile`) that installs the packaged
  app, runs as UID 10001, writes only to `/data`, and ships a liveness health
  check. Added a **compose stack** with optional `llm` (Ollama) and `tls` (Caddy)
  profiles, read-only root filesystem, dropped capabilities, and resource limits.
- Added **fail-closed startup preflight**. Under `RECALLTRACE_ENV=production`,
  the API refuses to start unless auth, HTTPS enforcement, HSTS, a host
  allowlist, and a request limit are configured. `recalltrace-preflight` reports
  the same findings in CI or before a deploy.
- Added **online backup and verified restore** tools using SQLite's backup API,
  with SHA-256 manifests, `integrity_check`, digest-mismatch rejection, and a
  timestamped pre-restore safety copy.
- Added installable **ops entry points** (`recalltrace-preflight`,
  `recalltrace-backup`, `recalltrace-restore`) so container images do not need
  the repository `scripts/` directory.
- Added **JSON logging** (`RECALLTRACE_LOG_FORMAT=json`), `/health/live`, and
  `/health/version` (environment, build SHA, build time).
- Restricted `X-Forwarded-*` trust to `RECALLTRACE_TRUSTED_PROXIES` (IPs/CIDRs)
  and disabled Uvicorn's own proxy-header rewrite, so a direct client cannot
  spoof HTTPS or its rate-limit identity. An untrusted forwarded request now
  gets `426`; a trusted one gets `200`.
- Added env overrides for the scenario directory and audit path so an installed
  wheel or container image does not depend on the source tree layout.
- Added a `container` CI job that builds the image, proves the unconfigured
  image fails preflight, then verifies `426` for plaintext, `401` for a bad key,
  and `200` for an authenticated HTTPS-forwarded request.
- **441 backend tests pass** locally (up from 417). Container image build was
  **not** run on this machine because the Docker daemon was unavailable; that
  job runs in CI. See the [deployment runbook](docs/deployment.md) and
  [Day 55 results](docs/progress/day-55-results.md).

### Day 54 - Security hardening and deployment controls

- Added **action-scoped principals**: keys can be `read`, `write`, or `admin`.
  Direct legacy CRUD and proposal approve/reject/rollback require `admin`;
  proposal creation and working-memory mutations require `write`; retrieval and
  advisory reads require `read`. Keys without `actions` keep full scope.
- Added a **shared SQLite rate limiter** (`RECALLTRACE_RATE_LIMIT_BACKEND=sqlite`)
  so multiple worker processes on one host share a window, plus **auth-failure
  throttling** (`RECALLTRACE_AUTH_FAILURE_LIMIT`) against key guessing.
- Added **transport controls**: optional HTTPS enforcement (`426`), HSTS on
  HTTPS responses, a host allowlist, and a payload-size cap (`413`).
- Hardened request handling: caller request IDs are validated and regenerated if
  unsafe, and security rejections are logged as structured events.
- Added CSP, CORP, and cross-domain-policy headers alongside the existing
  `nosniff`/`DENY`/`no-referrer`/`no-store` set.
- New [security and deployment guide](docs/security.md) with a threat model,
  configuration table, reverse-proxy checklist, and disclosed residual risks.
- **417 backend tests pass** locally (up from 401). Still absent: a real identity
  provider, encryption at rest, a cross-machine limiter, and an observed HTTPS
  deployment.

### Day 53 - Decision Dependency Map, BM25, scoped keys

- Added the project's differentiating feature: a causal **Decision Dependency
  Map**. It ablates retrieved notes, then reports load-bearing notes, redundant
  notes, notes sufficient alone, minimal supporting sets, a fragility ratio, and
  an aggregate blast radius ("if I forget this, which decisions break?"). It
  ships as `scripts/analyze_dependencies.py` and `POST /decision/dependencies`.
  It is exact and free with the deterministic oracle; live-model ablation is
  stochastic and combination-bounded. See
  [the feature doc](docs/decision-dependency-map.md).
- Replaced the ad-hoc IDF sum with **BM25** (`lexical_bm25_v3_normalized`) and
  exposed per-note `content_terms` and `fact_key_terms` so every match can be
  explained. Dev and old-holdout precision/recall were unchanged by the switch.
- Fixed a real tokenizer defect: possessions such as `POL-204's` leaked a bare
  `s` token that matched unrelated notes. Single-character tokens are now
  dropped, and `wrote`/`written`/`author` unify.
- Authored two further holdouts. **v3 first run** (blind) scored P 0.733/R 0.786
  and 17/20 correct; it exposed the possessive and `wrote` defects. The post-fix
  run scored P 0.933/R 1.000/20 correct but is **not blind**. **v4 first run**
  (fresh, blind) scored **P 0.722/R 1.000, 19/19 correct** with the deterministic
  oracle. Extras are honest shared-term matches (`inspect`, the year `2026`),
  not missed answers.
- Ran v4 once against local **granite4.2:8b**. On the unchanged exact-match
  rubric the original prompt scored **12/19 fixed** and **11/19 agent-selected**,
  with one hard failure. Most misses were correct prose that did not equal the
  terse key; one was a genuine temporal miss (current plan instead of the
  pre-2026 plan). An explicit value-only output contract then raised both paths
  to **16/19** without changing the rubric; one format-only miss, one genuine
  temporal miss, and one unstable invocation failure remain. The live agent is
  **not** shown to be reliable, and the 19/19 oracle result is not live accuracy.
- Added **subject-scoped API keys** (`RECALLTRACE_API_KEYS`): each key maps to a
  principal and optional subject globs; scoped keys cannot read, retrieve, or
  write outside their subjects, and malformed config fails closed with `503`.
- **401 backend tests pass** locally (up from 381). Raw results are in
  [Day 53 results](docs/progress/day-53-results.md). Independent label
  adjudication, a live-model v4 run, HTTPS, and a second-machine run remain open.

### Day 51 - Retrieval normalization, deployment controls, storage, instrumentation

- Replaced raw word overlap with a documented normalization layer: a light
  stemmer, a small general-English synonym lexicon, and a generic-term guard.
  Development retrieval rose from P 0.636/R 0.778 to **P 0.643/R 1.000**; the
  already-inspected old holdout rose from P 0.750/R 0.600 to **P 0.833/R
  1.000**. Retrieval remains lexical, not semantic.
- Authored a fresh sealed holdout (`lifecycle_holdout_v2.json`). Its **first
  run** scored P 1.000/R 0.900 and exposed a real defect: the subject ID
  `SHIP-55` was canonicalized through the verb `ship` into the `deliver` group.
  After removing the ambiguous variants and adding a regression test, the
  post-fix run scored P 1.000/R 1.000, but it is **no longer blind** because
  the file was used to find the bug. Both runs are stored.
- Added **opt-in** deployment controls: shared-key auth
  (`RECALLTRACE_API_KEY`), per-process request limiting
  (`RECALLTRACE_RATE_LIMIT`), request IDs, and hardening headers. These are a
  single-tenant gate, not multi-user identity or per-tenant isolation.
- Enabled SQLite **WAL**, `busy_timeout=5000`, `foreign_keys=ON`, and
  `synchronous=NORMAL` on every connection.
- Exported agent/evaluation usage: elapsed time, model calls, and planner and
  answer tokens where the provider reports them; unavailable values stay
  `None` instead of being invented.
- **381 backend tests pass** locally (up from 363). Frontend/browser checks,
  remote CI, independent label adjudication, and a second-machine run were not
  part of this pass and remain open. See
  [Day 51 results](docs/progress/day-51-results.md).

### Days 46–50 - Showcase and final evaluation candidate

- Built an isolated static walkthrough with synthetic harmful, clean, and
  inconclusive memory-change examples, lifecycle explanations, screenshots,
  and a short browser recording. The packaged build has no interactive API.
- Verified the built page in Chromium for keyboard navigation, mobile layout,
  same-origin assets, no API calls, and automated WCAG rules; the local review
  browser workflow covers approvals, blocks, rollback, and API outage recovery.
- Ran frozen synthetic holdouts without post-result tuning: retrieval found
  **6/10** required notes versus an 8/10 target; the live Granite agent scored
  **7/12** versus an 8/12 target and abstained on all four unanswerable cases.
  Raw Laya missed **12/12** harmful-priority cases; the deterministic safety
  gate stayed authoritative. See [results](docs/evaluation-results.md).
- Final architecture, reproduction, walkthrough, resume wording, and release
  audit are documented. No public deployment, remote CI result, independent
  label review, or hands-on screen-reader result is claimed. The release is
  **not tagged or published** while those gates remain open.

See [architecture](docs/architecture.md), [showcase](docs/showcase.md),
[evaluation](docs/evaluation-results.md), and [release audit](docs/release-checklist.md).

### Days 42-45 - Development evaluation and local release checks

- Added an 11-task, two-domain synthetic lifecycle evaluation and a 36-case
  six-operation Laya advisory pilot. The key-aware fake control checks
  evidence availability; a small live Ollama pilot exposed answer and
  abstention failures. These are development results, not final accuracy.
- Fixed subject-token retrieval noise (precision 0.438 to 0.636 at limit two;
  recall remained 0.778) and stopped the agent repeating an empty search.
  Two paraphrased queries still missed relevant notes.
- Raw Laya priority missed all 12 labelled harmful cases in the operation
  pilot. The deterministic harmful gate stayed urgent; Laya remains optional
  advice and cannot approve memory writes.
- Added a synthetic one-machine demo command, setup/migration and license
  guidance, expanded local CI checks, and a manual screen-reader checklist.
  Local checks passed: 361 backend in a fresh temporary Python environment,
  18 frontend unit, four browser tests, and production build. A second-machine
  setup, remote GitHub CI, and hands-on screen-reader run have **not** been
  verified. A local Python dependency audit passed after upgrading bundled
  `pip` and `setuptools`.

See the [evaluation protocol](docs/evaluation-protocol.md),
[local setup](docs/setup-demo.md), and [Day 42-45 progress](docs/progress/day-45-results.md).
The API remained localhost-only and synthetic; at that point there was no
authentication or per-user access control. The held-out cases were later run
for Day 48; independent label review remains outstanding.

### Days 38-41 - Browser verification, retrieval, agent, migration and CI

- Four browser tests passed against a disposable local API. Tested keyboard
  navigation, mobile layout, human review/feedback/rollback, stale and harmful
  gates, error recovery, and axe-core WCAG scans on review screens.
- Added latest-version lexical retrieval with explicit subject and validity
  filters, bounded context, conflict/missing-source warnings, and real traces.
- Added a bounded memory-using agent. Saved facts remain pending proposals;
  human review and fresh-version checks are required before active writes.
- Added revisioned SQLite metadata migration, explicit backup/restore command,
  and a weight-free backend CI workflow. Local verification: 346 backend tests,
  18 frontend tests, four browser tests, and production build passed. Remote CI
  has not been observed yet.

See [memory agent and migration guide](docs/memory-agent.md) and
[Day 38–41 progress](docs/progress/day-41-results.md). This remains a local,
synthetic workflow; subject filters do not authenticate users. Day 42 broader
multi-domain evaluation is still planned.

### Days 35-37 - Local review UI and feedback

- Added a React/TypeScript/Vite workspace for saved proposals, before/after
  evidence, sources/versions, summary lineage, and memory history.
- Added confirmed human approve/reject/rollback actions and categorized
  reviewer feedback without bypassing server-side gates or version checks.
- Added opt-in Laya advice for saved reports; it sees aggregate flags only,
  cannot authorize writes, and shows unavailable/disagreement states.
- Verification: 321 backend tests, 18 frontend tests, and the TypeScript/
  production build passed. A temporary-database localhost proxy/API smoke
  check applied and rolled back a clean synthetic proposal.

See [local review UI setup](docs/review-ui.md). That Day 35–37 status predates
the Day 38 browser checks. The UI remains local and synthetic, with
self-declared reviewer identities.

### Days 31-34 - Stored memory review and rollback

- Added exact stored-version previews for add, update, summarize, delete,
  retrieve, and filter, with an unchanged-input control for every task case.
- Persist proposals, evidence snapshots, reports, answer-key provenance, and
  provider configuration so a human can reopen what was tested.
- Added explicit approve/reject actions, atomic application with fresh version
  checks, and rollback that refuses to overwrite later edits.
- Tested lost summary exceptions, stale retrieval, irrelevant additions,
  misleading notes, concurrent approvals, and failed-write recovery.
- The full suite passed: 313 tests. A synthetic temporary-database demo
  exercised all six operations and restored the original visible content.

Run `python -m scripts.check_memory_review` for the demo. See
[stored memory review](docs/memory-review.md) for API examples and limitations.
Retrieval/filter approval records a context snapshot; it does not write a
persistent working-memory session. Legacy `/memories` writes are a local admin
path and can be disabled. Deletion is reversible forgetting, not permanent
erasure. The demo remains local and synthetic; no new live-model accuracy
claim is made by these tests.

### Days 27–30 - Research-prototype checks

- Added 18 labelled synthetic Laya review cases with separate development and
  held-out splits, a confusion matrix, and a harmful-as-low miss count.
- Compared two question wordings and two local Laya checkpoints. The selected
  general-English/explicit setup matched 4/9 synthetic holdout labels; it
  marked one of three high-priority cases `low` and the other two `medium`.
  The holdout had already been inspected in an earlier run, so this is
  exploratory—not a deployment-quality accuracy estimate.
- Added an explicit review-priority floor: a deterministic `harmful` finding
  stays urgent even when Laya says `low`. Laya remains advisory.
- Added repeated before/after trials with an unchanged-input control, plus a
  weight-free, read-only local demo.

In a three-trial local check, `qwen3.5:4b` produced invalid candidate answers
and the report stayed inconclusive. `granite4.2:8b` produced stable `Yes`
baseline/control answers and stable `No` candidate answers on one synthetic
software-version task. This is a limited observation, not a general model
benchmark.

Run `python -m scripts.run_research_demo` for the synthetic demonstration.
See [research-prototype methods and limits](docs/research-prototype.md).
The full product still needs broader evaluation and release work in the roadmap.

### Day 26 - Local Laya smoke check

- Added a repeatable script with three labelled, synthetic memory-change
  reports. It prints the deterministic gate next to the real local Laya
  priority, confidence, and elapsed time.
- The checkpoint is loaded from `RECALLTRACE_LAYA_MODEL_DIR`; the script keeps
  Hugging Face offline during inference.
- A live local run matched 1 of 3 expected priorities. Laya marked even the
  harmful example `low`. Its confidence has not been calibrated for RecallTrace.
  The deterministic gate still reported `harmful`. Treat
  Laya's priority as experimental; see [Day 26 results](docs/progress/day-26-results.md).

### Day 25 - Optional local Laya Review Radar

- Added an opt-in Laya adapter that assigns a human-review priority to a
  multi-question preservation report.
- Laya sees only aggregate counts and warning kinds, not raw memory or question
  text. The existing deterministic gate remains separate and authoritative.
- A missing model or invalid Laya reply is reported without losing the suite
  result. No memory change is applied automatically.

Laya is an optional local dependency. Automated tests use fake Laya responses;
the three-case live check is not an accuracy study. See
[local Laya setup](docs/laya-review.md).

### Days 21-24 - Evidence review and multi-question tests

- Trace task citations to caller-supplied source and version metadata.
- Warn about notes marked stale, same-subject notes with different text, and
  unseen citations; warnings do not decide which note is true.
- Preview one proposed memory change against several independent questions.
- Triage a suite as `harmful`, `inconclusive`, or `ready_for_review`.

`ready_for_review` still requires human approval and never applies a change.
The suite uses optional exact answer keys; tests with fake providers do not
establish live-model accuracy. See
[task-neutral preservation](docs/task-preservation.md) for the contract and
limits.

### Days 19–20 - Task-neutral preservation previews

- Added an open-text task adapter that does not assume a shop or return-policy
  question. The existing return-policy demo remains available.
- Added a generic Ollama prompt with citation and missing-information checks.
- Added independent before-and-after runs for a proposed memory change, with
  optional exact answer keys and project-supplied checks.
- Added a task preservation API and a fictional software-version example.

The generic API previews a change only; it does not save it. A changed answer
is not automatically a wrong answer. Without an answer key or applicable check,
the report marks correctness as unknown. See
[task-neutral preservation](docs/task-preservation.md) for an example and
limitations. These additions have fake-provider tests, not a claimed live-model
accuracy result.

### Day 18 - Reusable decision checks

- Added a check runner that accepts project-supplied decision checks.
- Reports `unknown` when no check applies, `failed` when a check finds an issue,
  and `checks_passed` only for checks that actually ran.
- Moved the return-date audit behind an optional return-specific check.
- Added a non-shop memory-change comparison test using project-version memory.
- The full test suite passed locally: 200 tests.

`checks_passed` does not mean an entire AI answer is correct. The general
runner does not assume shop rules, and an unverified answer is never labeled
safe by that runner. The current Ollama demo prompt and outcome choices are
still tailored to yes/no return decisions; broader agent adapters remain work
for later days. The Day 17 live-model findings remain in
`docs/progress/day-17-results.md`.

See [project-supplied decision checks](docs/decision-checks.md) for the check
contract and the meaning of each status.

## Reliability features

RecallTrace protects the memory system with:

- Safe responses when memory storage is unavailable
- Clear recovery actions for different failure types
- Transaction rollback to keep database sessions usable
- Separate liveness and readiness health endpoints
- Limited retry attempts for safe read operations
- No automatic retries that could duplicate memory writes
- Audit records without private memory content
- Continued API operation when the audit log is unavailable
- SQLite WAL, busy timeout, and foreign-key enforcement on every connection
- Opt-in shared-key auth, per-process request limits, request IDs, and hardening headers

## Development progress

- Day 1: Project planning and initial structure
- Day 2: Local Ollama model and tool-calling checks
- Day 3: FastAPI backend foundation
- Day 4: Scenario models, loader, and API
- Day 5: Versioned long-term memory storage
- Day 6: Long-term memory API
- Day 7: Short-term working memory
- Day 8: Context filtering, summarization, and compaction
- Day 9: Reliability policies, health checks, retries, and audit logging
- Day 10: Automatic rolling summaries with protected-fact preservation
- Day 11: Persistent working memory and restart recovery
- Day 12: Summary history, archived messages, and rollback
- Day 13: Decision models, scenario evaluator, and decision API
- Day 14: Before-and-after decision comparison and preservation reports
- Day 15: Memory-based Ollama decision provider and live-model validation
- Day 16: AI before-and-after reports with explicit invalid-reply handling
- Day 17: Qwen comparison, bounded correction retry, and date-claim checks
- Day 18: Project-supplied checks and a non-shop memory-change example
- Day 19: Open-text task models and a task-neutral Ollama provider
- Day 20: Generic before-and-after preview, API, and non-shop example
- Day 21: Source/version tracing for task evidence and citations
- Day 22: Stale, possible-conflict, and unseen-citation warnings
- Day 23: Multi-question preservation suite and API
- Day 24: Conservative suite review gate; no automatic memory writes
- Day 25: Optional local Laya advisory priority and failure isolation
- Day 26: Labelled local Laya smoke check and setup guidance
- Day 27: Synthetic Laya development/holdout dataset and error counts
- Day 28: Exploratory checkpoint and question-wording comparison
- Day 29: Repeated task trials with an unchanged-input control
- Day 30: Reproducible research demo and measured limitations
- Day 31: Stored-version bridge and six memory-operation previews
- Day 32: Saved proposals, frozen evidence, reports, and provider configuration
- Day 33: Human decisions and atomic, version-checked application
- Day 34: Rollback, audit/write-failure recovery, and forgetting semantics
- Day 35: Local frontend foundation and API-connected saved review workspace
- Day 36: Memory/version explorer, evidence comparisons, and visibility snapshots
- Day 37: Confirmed human review, categorized feedback, and saved-report Laya advice
- Day 38: Local browser, keyboard, mobile, approval/rollback and accessibility checks
- Day 39: Bounded lexical retrieval, validity metadata, context traces and metrics
- Day 40: Bounded memory tool loop and human-reviewed save proposals
- Day 41: SQLite migration, backup/restore and backend CI workflow
- Day 42: Two-domain synthetic lifecycle and six-operation Laya development evaluation
- Day 43: Retrieval relevance and empty-search fixes, repeated-summary and scale checks
- Day 44: Synthetic one-machine demo command, setup and license inventory
- Day 45: Expanded CI workflow and local backend/frontend/browser checks
- Day 46: Isolated synthetic static showcase
- Day 47: Built-showcase and local review browser verification
- Day 48: Frozen two-domain lifecycle and six-operation Laya holdouts
- Day 49: Architecture, screenshots, walkthrough and accurate portfolio notes
- Day 50: Release audit; publication gates remain open
- Day 51: Normalized retrieval, fresh v2 holdout, opt-in security gate, SQLite WAL, usage export
- Day 53: Decision Dependency Map, BM25 retrieval, subject-scoped keys, blind v3/v4 holdouts
- Day 54: Action scopes, shared SQLite limiter, auth throttling, HTTPS/HSTS/host/payload controls

The recorded tool checks are feasibility results, not full agent
performance results.

## Roadmap

Day 30 was the research-prototype milestone and Day 42 the local-workflow
milestone. Day 50 produced a packaged portfolio candidate, not an unconditional
release: the frozen quality targets and several independent checks remain
open. See the [roadmap](docs/roadmap.md) and [release audit](docs/release-checklist.md).

## License

RecallTrace is available under the MIT [LICENSE](LICENSE).
