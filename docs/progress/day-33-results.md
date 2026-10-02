# Day 33 - Human decisions and guarded application

- Added list/reopen/approve/reject endpoints for saved proposals.
- Only a pending proposal with a `ready_for_review` report can be applied.
  Harmful and inconclusive reports are blocked; Laya cannot authorize a write.
- Recheck all tested stored versions, then write memory versions, proposal
  state, and audit records in one SQLite transaction. Multi-note summaries
  append the consolidated target and source tombstones together.
- Repeated approvals are idempotent. Concurrent proposals sharing a base
  version cannot both apply. A changed dependency requires a fresh preview.
- Labelled legacy memory CRUD as a local admin path; setting
  `RECALLTRACE_ENABLE_ADMIN_WRITES=false` disables its write endpoints.

Reviewer names are self-declared local audit metadata, not authenticated user
identities. Approved retrieval/filter snapshots do not write persistent session
context. Public access control remains later roadmap work.

End-of-block verification: 313 tests passed, including API and concurrency tests.
