# Day 35 - Frontend foundation

- Added a local React/TypeScript/Vite workspace with a committed npm lockfile.
- Connected read-only memory, version-history, proposal-list, and detail APIs
  through a localhost Vite proxy; no broad CORS setting or admin-write UI.
- Added loading, empty, error/retry, status filtering, pagination, and basic
  response-shape checks. Obsolete reads are cancelled.
- Show operation type and saved key/check coverage without claiming that one
  proposal certifies every instance of an operation.
- Added a new-file-only synthetic demo seed; it never overwrites an existing DB.

Verification across Days 35-37: 321 backend tests, 18 frontend tests, and the
TypeScript/production build passed. A localhost proxy/API smoke test succeeded
against a temporary database. Browser visual checks were unavailable, not
passed. Setup: [review UI](../review-ui.md). Day 38 remains separate.
