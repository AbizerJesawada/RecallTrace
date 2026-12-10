# Case study: Decision-preservation testing for AI-agent memory

## Problem

Most agent-memory demos show that a note can be stored and retrieved. They rarely
show whether changing that memory changes a decision the agent was previously
able to make correctly. A summary can drop an exception, a stale policy can
remain active, and a forgotten order fact can make a support answer impossible.

RecallTrace treats a memory edit like a code change: preview it, test the
decision before and after, require human review, version the result, and roll it
back if needed.

## Constraints

- Local and synthetic only; no real customer data.
- Model output is untrusted and must never authorize a write.
- Every stored fact must resolve to an exact database version.
- Reviews must survive restarts and remain auditable.
- A failing test must not be bypassable through an accidental direct write.
- The project must run without downloading model weights for the default demo.

## Design

```text
React review workspace
        |
        v
FastAPI proposal/review API
        |
        +--> SQLite versioned memory + proposal/audit tables
        +--> preservation runner (synthetic or Ollama provider)
        +--> bounded memory agent (proposal-only writes)
        +--> human approval / rollback
        +--> regression library and lifecycle history
```

Key pieces:

- **Frozen proposals.** A preview stores the tested versions, task inputs,
  attempts, checks, and a machine-readable report.
- **PASS / FAIL / UNKNOWN gate.** Answer keys and checks are caller-supplied;
  model answers are evidence, not authorization.
- **No-change controls.** Repeated attempts with unchanged input detect unstable
  model behaviour before a change is trusted.
- **Human decision.** Approval is an atomic, version-checked write. Rollback
  appends restoring versions rather than rewriting history.
- **Regression preservation tests.** A reviewed failure can become an immutable
  regression case. Active cases replay automatically for future proposals that
  touch their stored memories.
- **Audited lifecycle.** Retirement and reconfirmation use compare-and-swap
  review, hash-chained revisions, and cross-checks against the proposal audit
  trail. Adding or changing a relevant test makes older previews stale.
- **Fail-closed operations.** Production preflight requires auth, HTTPS/HSTS, a
  host allowlist, and a request limit. Legacy direct memory CRUD defaults to off
  in production; proposal and regression guards cannot be skipped accidentally.

## Deliberate trade-offs

- **SQLite, not a distributed store.** This keeps the demo reproducible and the
  audit trail inspectable. The cost is a single-writer design and a host-local
  default limiter; Redis is optional for multi-machine rate limiting.
- **Append-only history.** Regression revisions and memory versions are never
  rewritten. The cost is that a true privacy purge needs a separate policy and
  tooling.
- **Explicit human keys.** The project does not treat model answers as ground
  truth. The cost is that a reviewer can still enter a wrong key; the system
  records who confirmed it and why.
- **Localhost interactive API.** The static showcase is public-safe, but the
  interactive review workspace is deliberately not exposed without a real
  identity and isolation layer.

## Verification

- 542 backend tests, 96 frontend unit tests, and 7 Playwright browser tests.
- GitHub Actions covers backend, frontend, dependency audit, and container smoke
  tests; the static showcase deploys through GitHub Pages.
- The fresh v4 retrieval holdout reached precision 0.722 / recall 1.000 with the
  deterministic oracle. A live Granite run reached 16/19 after an explicit
  value-only output contract.
- Raw Laya priority missed all 12 labelled harmful-priority holdout cases. It is
  retained only as optional advice and cannot weaken the deterministic gate.

These are synthetic development results, not a claim of general reliability.

## What I would build next

A production version would need a real identity provider/OIDC, encryption at
rest, a retention and purge policy, managed Redis failover, independent
evaluation-label adjudication, and an observed public HTTPS deployment. Those
are deliberately left as documented gaps rather than hidden behind a demo.

See the [architecture](architecture.md), [security model](security.md), and
[release audit](release-checklist.md).
