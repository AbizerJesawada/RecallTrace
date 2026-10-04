# Architecture and trust boundaries

RecallTrace is a local, synthetic agent-memory research prototype. Its review
loop is deliberately split so a model's proposed memory action is not itself
an authorization to change active memory.

1. **Ingest and select.** Source-linked conversation facts can become proposed
   notes. Selection rejects or marks noisy, secret, duplicate, and ambiguous
   material instead of silently making it authoritative.
2. **Store and retrieve.** SQLite keeps subjects, versions, sources, validity
   and reversible history. Bounded lexical retrieval builds a context snapshot
   and reports exclusions (wrong subject, old/expired version, missing source,
   and conflict). This is not semantic search.
3. **Agent/tool boundary.** A bounded Ollama loop can choose retrieve,
   remember/propose, answer, or skip. Server-side validation and budgets limit
   the loop. A `remember` choice creates a proposal, not an active write.
4. **Preservation and review.** Before/after tests run on frozen evidence for
   each operation. Applicable checks and answer keys distinguish harmful,
   inconclusive, and reviewable changes. A human inspects the report. Laya may
   add an advisory priority but cannot lower the deterministic gate.
5. **Apply and recover.** Approval checks the expected memory version before
   an atomic apply. Stale proposals fail closed. Audit/history support
   rollback and restart recovery. Forgetting removes a note from normal use
   while retaining history and backups; it is not permanent deletion.

The synthetic return-policy example has domain-specific policy/date checks.
Task-neutral preservation supports other domains with caller-supplied keys or
checks; without them correctness stays unknown. The Day 48 holdout found
retrieval and live-answer misses, so the system is not a general reliability
guarantee. See [measured results](evaluation-results.md).

The static [showcase](showcase.md) is a separate, prerecorded React bundle.
It never calls the API or writes memory. The local interactive React workspace
uses the FastAPI backend and SQLite; it has no user authentication or
per-user isolation. Do not expose that workspace to the public internet or
ingest real customer data.

AgeMem inspired the explicit memory operations. RecallTrace did **not**
reproduce AgeMem's reinforcement-learning training or claim its performance.
Laya is an optional local review-priority experiment, not the memory agent or
a trained component of this project.
