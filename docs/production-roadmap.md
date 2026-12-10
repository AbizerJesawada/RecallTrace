# Production roadmap and accepted limitations

RecallTrace is a **portfolio and research prototype**. The v0.1.x line is not a
production service and does not claim to be one. The gaps below are deliberate
scope boundaries, not hidden defects or unfinished demo behavior.

They are tracked as GitHub issues so they are visible without being confused
with portfolio-release blockers.

## Accepted limitations

| Gap | Why it is out of scope for v0.1.x | What a production phase needs |
| --- | --- | --- |
| OIDC / real identity | The demo uses optional bearer keys with declared reviewer names. | OIDC discovery, JWKS rotation, token audience/issuer checks, user mapping, session revocation, and tests against a local identity provider. |
| Encryption at rest | SQLite, WAL files, audit logs, and backups are plaintext on disk. | Encrypted volumes or SQLCipher, key management/rotation, encrypted backups, restore drills, and a preflight for the selected mode. |
| Retention / purge | History is append-only by design so audits and regression revisions remain inspectable. | A reviewed retention policy, legal/operational sign-off, dry-run and audited purge tooling, backup expiry, and tests proving proposal/regression integrity after deletion. |
| Public API deployment | The public artifact is the isolated static showcase. Exposing the interactive API requires identity, isolation, and operational ownership. | A hosted environment with TLS, managed secrets, monitoring, backups, rate limiting, incident response, and a real-data privacy review. |
| Hands-on screen-reader audit | Automated axe/WCAG checks pass, but they are not a substitute for manual testing. | Narrator/NVDA/VoiceOver passes on the primary flows, with findings and fixes recorded. |
| Independent label adjudication | Evaluation labels are synthetic and author-defined. | A separate reviewer, an adjudication protocol, retained disagreements, and a frozen confidence report. |

## What is implemented

- Versioned memory operations and exact-version reads
- Frozen proposals, before/after tests, no-change controls, human approval, rollback
- Human-confirmed regression tests with append-only retirement/reconfirmation
- Scoped API keys, HTTPS/HSTS, host/payload limits, auth throttling
- Per-process, host-shared SQLite, or optional cluster-wide Redis rate limiting
- Fail-closed production preflight and direct-admin-write protection
- Docker/compose packaging, health endpoints, and verified online backup/restore
- Static, public-safe synthetic showcase and green CI

## Promotion criteria

A future production release should not remove this document. It should add
evidence that each accepted limitation was either implemented or explicitly
accepted by the deployment owner. The [release audit](release-checklist.md)
remains the final gate.
