# Day 34 - Rollback, transaction recovery, and retention semantics

- Added rollback of approved proposals by appending restoring active versions.
  Add rollback hides the new note; delete rollback restores it; summary
  rollback restores every consolidated source. History remains intact.
- Refuse rollback when an affected memory has a later edit. Repeated rollback
  returns the recorded result without another write or audit event.
- Tested failed audit writes and partial multi-note write failures. The whole
  transaction rolls back and the session can perform a later successful action.
- Documented reversible forgetting versus permanent erasure. Tombstones,
  historical versions, proposal snapshots, and reports retain content; these
  endpoints do not offer permanent privacy erasure.
- Added `python -m scripts.check_memory_review`, which tests all six operations
  and their approval/rollback behavior in temporary databases with synthetic
  rules. Every operation restored its original visible content; retrieval and
  filtering wrote no active memory versions.

Verification: 313 tests passed in 11.29 seconds, with four dependency
deprecation warnings. This session used a temporary official Python 3.11.9
runtime with the project's installed packages because the existing virtualenv
launcher was unavailable. Tests used a separate temporary database. The demo
reported `production_memory_writes: false`; no live-model benchmark was run.
