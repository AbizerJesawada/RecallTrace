# Draft portfolio release notes — not published

RecallTrace is a local agent-memory debugging prototype. The candidate
includes versioned memory operations, bounded retrieval/context traces, a
tool-choosing Ollama agent whose proposed saves require human review,
before/after preservation tests, human-confirmed reusable regression tests with
audited retirement/reconfirmation, safety gates, rollback, a localhost review
workspace, and an isolated synthetic static showcase.

Local checks passed: 542 backend tests, 96 frontend unit tests, seven normal
Chromium end-to-end tests, one isolated static-showcase browser test, `ruff`,
targeted `mypy`, `prettier --check`, `pip-audit`, and both frontend builds. The [held-out evaluation](evaluation-results.md) did **not**
meet its predeclared demo criteria: retrieval found 6/10 required notes and
the live agent scored 7/12 strictly. A later Day 51 normalization pass raised
development retrieval to P 0.643/R 1.000 and the already-inspected old holdout
to P 0.833/R 1.000; its fresh sealed v2 set first ran at P 1.000/R 0.900,
exposed a real synonym bug, and scored P 1.000/R 1.000 after the fix, so that
post-fix result is no longer blind. Day 53 replaced the ranker with BM25,
added match explanations and the [Decision Dependency Map](decision-dependency-map.md),
and authored two more holdouts: v3 first ran at P 0.733/R 0.786 (17/20) and
exposed possessive and `wrote` defects; the fresh v4 first ran at
**P 0.722/R 1.000 (19/19)** with the deterministic oracle. A live
granite4.2:8b run on v4 scored **12/19 fixed and 11/19 agent** on exact match;
an explicit value-only output contract then raised both to **16/19** without
changing the rubric, leaving one format-only miss, one genuine temporal error,
and one unstable invocation failure. Raw Laya missed all 12 harmful-priority holdout
cases; its advice is optional and cannot weaken the deterministic gate. No
broad reliability claim is made.

The [static showcase](showcase.md) and [recorded walkthrough](walkthrough.md)
contain synthetic, precomputed data only. The interactive API must stay on
localhost with synthetic data. Day 54 added action-scoped keys (`read`/`write`/
`admin`), a shared SQLite rate limiter, auth-failure throttling, payload caps,
optional HTTPS/HSTS enforcement, a host allowlist, and an optional Redis backend
for cross-machine rate limiting. It still has **no real identity provider,
encryption at rest, managed Redis failover, or observed public HTTPS
deployment**. Day 55 added a non-root container image, a compose stack with
optional Ollama and TLS profiles, a hardened systemd unit, fail-closed startup
preflight under `RECALLTRACE_ENV=production`, JSON logging, `/health/live` and
`/health/version`, and digest-verified online backup/restore tools. Forwarded
headers are trusted only from `RECALLTRACE_TRUSTED_PROXIES`, with Uvicorn's own
proxy rewrite disabled. Production defaults `RECALLTRACE_ENABLE_ADMIN_WRITES` to
false and the preflight rejects explicitly enabling the legacy direct-CRUD path,
so proposal review and saved regression guards cannot be bypassed accidentally.
The image and configured container smoke test were verified locally; the
`container` CI job repeats the build and security checks. See the [deployment runbook](deployment.md) and
[security guide](security.md). Reversible forgetting retains version history and
backups. AgeMem inspired the memory operations, but its reinforcement-learning
training was not reproduced.

**Publication is pending**, not scheduled automatically: there is no GitHub
remote/public URL, remote CI observation, independent label adjudication, or
hands-on screen-reader result. The source is released under the MIT
[`LICENSE`](../LICENSE). The [release audit](release-checklist.md) must be
revisited before creating a tag or GitHub release.
