# Day 25 results — optional local Laya Review Radar

- Added a local-only Laya adapter that asks one typed review-priority question
  about a compact preservation-suite summary.
- The summary excludes raw memory contents, questions, answer text, reasons,
  and task IDs.
- Added an opt-in API endpoint that returns both the unchanged deterministic
  suite report and a separate Laya signal or error.
- Kept Laya optional and lazy-loaded from an explicit local checkpoint path.
  A missing checkpoint does not prevent the normal suite report.
- Added mock-based unit and API tests; no live-model accuracy result is claimed.

See [local Laya review](../laya-review.md) for setup and limitations. Laya is
advisory only; it never authorizes or applies a memory change.
