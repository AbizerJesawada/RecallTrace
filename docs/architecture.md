# Architecture and trust boundaries

RecallTrace is a local, synthetic agent-memory research prototype. Its review
loop is deliberately split so a model's proposed memory action is not itself
an authorization to change active memory.

1. **Ingest and select.** Source-linked conversation facts can become proposed
   notes. Selection rejects or marks noisy, secret, duplicate, and ambiguous
   material instead of silently making it authoritative.
2. **Store and retrieve.** SQLite keeps subjects, versions, sources, validity
   and reversible history. Bounded lexical BM25 retrieval builds a context
   snapshot, reports exclusions (wrong subject, old/expired version, missing
   source, and conflict), and explains each match with content and fact-key
   terms. This is not semantic search.
3. **Dependency analysis.** Given retrieved evidence, the Decision Dependency
   Map ablates notes one at a time and reports which are load-bearing,
   redundant, or sufficient alone, plus an aggregate blast radius. It is exact
   with the deterministic oracle and combination-bounded for live models.
4. **Agent/tool boundary.** A bounded Ollama loop can choose retrieve,
   remember/propose, answer, or skip. Server-side validation and budgets limit
   the loop. A `remember` choice creates a proposal, not an active write.
5. **Preservation and review.** Before/after tests run on frozen evidence for
   each operation. Applicable checks and answer keys distinguish harmful,
   inconclusive, and reviewable changes. A human inspects the report. Laya may
   add an advisory priority but cannot lower the deterministic gate.
6. **Apply and recover.** Approval checks the expected memory version before
   an atomic apply. Stale proposals fail closed. Audit/history support
   rollback and restart recovery. Forgetting removes a note from normal use
   while retaining history and backups; it is not permanent deletion.

The synthetic return-policy example has domain-specific policy/date checks.
Task-neutral preservation supports other domains with caller-supplied keys or
checks; without them correctness stays unknown. The Day 48 holdout found
retrieval and live-answer misses, so the system is not a general reliability
guarantee. Day 51 normalization and Day 53 BM25 improved lexical retrieval, but
it is still lexical; the fresh v4 holdout found every labelled note at precision
0.722 because related notes share terms. See
[measured results](evaluation-results.md) and the
[Decision Dependency Map](decision-dependency-map.md).

The static [showcase](showcase.md) is a separate, prerecorded React bundle.
It never calls the API or writes memory. The local interactive React workspace
uses the FastAPI backend and SQLite. It offers optional shared/per-principal
keys with subject and `read`/`write`/`admin` scopes, a per-process, host-shared
SQLite, or cluster-wide Redis rate limiter, auth-failure throttling, payload
caps, optional HTTPS/HSTS enforcement, and a host allowlist. Under
`RECALLTRACE_ENV=production` the API refuses to start without auth, HTTPS, HSTS,
a host allowlist, and a rate limit. It still has **no identity provider,
encryption at rest, or per-tenant isolation**, and Redis failover is external. Do not expose that workspace to the public internet
or ingest real customer data. See the [security guide](security.md) and
[deployment runbook](deployment.md).

AgeMem inspired the explicit memory operations. RecallTrace did **not**
reproduce AgeMem's reinforcement-learning training or claim its performance.
Laya is an optional local review-priority experiment, not the memory agent or
a trained component of this project.
