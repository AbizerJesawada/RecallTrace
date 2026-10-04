# Draft portfolio release notes — not published

RecallTrace is a local agent-memory debugging prototype. The candidate
includes versioned memory operations, bounded retrieval/context traces, a
tool-choosing Ollama agent whose proposed saves require human review,
before/after preservation tests, safety gates, rollback, a localhost review
workspace, and an isolated synthetic static showcase.

Local checks passed: 363 backend tests, 18 frontend unit tests, five normal
Chromium end-to-end tests, one isolated static-showcase browser test, and both
frontend builds. The [held-out evaluation](evaluation-results.md) did **not**
meet its predeclared demo criteria: retrieval found 6/10 required notes and
the live agent scored 7/12 strictly. Raw Laya missed all 12 harmful-priority
holdout cases; its advice is optional and cannot weaken the deterministic
gate. No broad reliability claim is made.

The [static showcase](showcase.md) and [recorded walkthrough](walkthrough.md)
contain synthetic, precomputed data only. The interactive API must stay on
localhost with synthetic data; it has no authentication or multi-user data
isolation. Reversible forgetting retains version history and backups. AgeMem
inspired the memory operations, but its reinforcement-learning training was
not reproduced.

**Publication is pending**, not scheduled automatically: there is no GitHub
remote/public URL, remote CI observation, independent label adjudication,
hands-on screen-reader result, or selected project source license. The
[release audit](release-checklist.md) must be revisited before creating a tag
or GitHub release.
