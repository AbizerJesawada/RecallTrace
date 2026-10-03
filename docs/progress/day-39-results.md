# Day 39 results — current-memory retrieval and measured context

- Added migration-backed subject, fact-key, validity, source-availability,
  origin, and message lineage metadata; legacy facts remain unknown-scoped.
- Added bounded lexical ranking over latest active versions with subject and
  date filters, conflict and missing-source exclusion, deduplication, context
  character limits, and per-note inclusion/exclusion reasons.
- Exposed `/agent/retrieve` and real ranking traces. No derived index exists,
  so update, forgetting, and rollback are reflected by reading current rows.
- Added measured elapsed time and available Ollama token counts for new agent
  calls and saved proposal attempts. Cost remains unmeasured. Input counts and
  per-call transport timeouts are bounded.
- Tests include wrong subject, inclusive validity edges, expired notes,
  missing source, conflicting dates, duplicates, truncation and scan budgets.
  A small labelled case checks precision/recall calculation; multi-domain
  relevance quality remains Day 42 work. Ranking is lexical and declared
  metadata is not verified truth.
