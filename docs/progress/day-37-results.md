# Day 37 - Human review, feedback, and advisory priority

- Added explicit confirmed approve/reject/rollback forms. The server's existing
  gate, fresh-version checks, atomic application, and idempotency remain in force.
- Block harmful/inconclusive approval, repeated clicks, and navigation during a
  write. Reload on a 409 conflict; never automatically retry decision POSTs.
  Require current-state refresh after an uncertain network result.
- Capture optional structured feedback categories beside the human reason.
  Store categorized decisions in a versioned envelope in existing audit text,
  expose category/reason separately, and preserve legacy plain-text decisions.
  No new database column or migration is required for this addition.
- Added opt-in Laya advice over aggregate saved flags, with report-hash binding,
  uncalibrated confidence label, disagreement display, unavailable/error states,
  and the deterministic priority floor. It never changes the approval gate,
  task report, or memory and never re-runs the task provider.

Verification: 321 backend tests (four existing deprecation warnings), 18
frontend tests, and TypeScript/production build passed. A real Vite proxy/API
smoke check applied and restored a clean synthetic proposal with categorized
feedback in a separate temporary DB. Laya tests used fake advisors; browser
automation was unavailable. Day 38 browser/accessibility testing remains open.
