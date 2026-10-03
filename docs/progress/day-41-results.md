# Day 41 results — SQLite migration and backend CI

- Added revisioned SQLite migration for metadata on existing databases;
  repeated migration is idempotent, legacy rows remain readable, and a future
  schema version fails safely.
- Added an explicit online backup and restore utility that refuses to overwrite
  an existing destination. Tested upgrade, backup/restore and reopen.
- Added weight-free backend GitHub Actions pytest workflow. Local verification
  passed; a remote CI run has not been observed in this session.
- The full local backend suite passed with 346 tests. Frontend unit tests: 18.
  Production TypeScript/build passed. Browser tests: four. The release remains
  local and synthetic; no real-data retention/erasure claim is made.

See [memory agent and migrations](../memory-agent.md) for contracts, setup and
remaining limits. Day 42 multi-domain lifecycle evaluation remains planned.
