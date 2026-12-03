# Local memory review workspace (Days 35-37)

The React/TypeScript/Vite frontend reads actual saved memory proposals and
version history from the FastAPI application. It never seeds data on page load
and offers no direct `/memories` admin-write action. All writes go through
the existing reviewed approve/reject/rollback endpoints.

## Start with an isolated synthetic database

From the project root, in your activated Python environment:

```powershell
python -m scripts.seed_review_ui --database data/review-ui-demo.db
$env:RECALLTRACE_DATABASE_PATH = (Resolve-Path "data/review-ui-demo.db").Path
$env:RECALLTRACE_ENABLE_ADMIN_WRITES = "false"
python -m uvicorn recalltrace.main:app --host 127.0.0.1 --port 8000
```

The seed command creates three pending update proposals: ready-for-review,
harmful, and inconclusive. It uses a deterministic synthetic provider, not
Ollama or Laya. It refuses an existing filename; choose another new filename
for another demo. Do not remove a user's normal database to reset the demo.
If creation fails partway, the partial demo file remains for inspection and
will not be silently overwritten.

In a second terminal, from the project root:

```powershell
cd frontend
npm ci
npm run dev
```

Open <http://127.0.0.1:5173>. Node 22.12+ is declared; development verification
used Node 24.15.0. The Vite server binds to localhost and proxies `/api` to
`http://127.0.0.1:8000`, avoiding a permissive CORS change. Port 5173 is strict:
if occupied, stop your previous development server or choose a port deliberately.
Keep the API and frontend terminals running while using the workspace.

This proxy is a development configuration, not a production deployment.
`npm run build` creates static assets; serving those elsewhere requires an
equivalent same-origin `/api` proxy. `npm run preview` is not a full-stack demo.

## Review flow

1. Select a queue status and a proposal. The queue supports 20-item pages.
2. Compare the original stored text and proposed operation. Inspect task
   attempts, exact-key results, project checks, citations, evidence warnings,
   guarded source versions, summary lineage, and no-change controls.
3. Inspect context visibility differences. Inclusion/exclusion is derived from
   the saved snapshots; relevance-ranking reasons and agent traces are not yet
   recorded. Missing metadata is labelled unavailable, never invented.
4. For a pending ready-for-review proposal with successful saved key
   comparisons, choose Approve. Enter a self-declared reviewer, a reason, and
   optional feedback category; explicitly confirm that you reviewed the evidence.
5. Harmful/inconclusive reports cannot be approved. Pending proposals may be
   rejected with a category and correction comment. Approved proposals can be
   rolled back if the server's fresh-version checks permit it.
6. A conflict reloads the report but does not retry the write. A network error
   leaves the outcome uncertain: refresh current state before another decision.
   Writes and navigation are disabled while a decision is pending.
7. Switch to Memory explorer for immutable version history. You can enter the
   exact ID of a forgotten memory to inspect retained versions.

Feedback categories: correctness, missing fact, source quality, privacy,
duplicate, stale context, and other. Feedback is part of the atomic decision's
audit entry, not independent ground truth and not model training. Existing
uncategorized decisions remain readable. An idempotent replay does not replace
the original actor, reason, category, or audit event.

Saved key comparisons show evidence for this proposal, not operation-wide
certification. Project checks marked `unknown` are not presented as passed.
Valid citation IDs alone do not establish that an answer is correct.

## Optional Laya advisory

Configure `RECALLTRACE_LAYA_MODEL_DIR` in the API terminal before starting the
API, following [local Laya setup](laya-review.md). Click Request Laya advice
explicitly: loading the page never triggers a model call.

`POST /memory-proposals/{proposal_id}/advisory` uses aggregate flags from the
saved report, not raw memory/question text, and does not re-run Ollama. It
returns the proposal ID, report hash, raw experimental priority, effective
priority, unavailable/error state, and `authorizes_application: false`.
The existing harmful/high and inconclusive/at-least-medium safety floors apply.
Advice is transient, not inserted into the saved report or its approval gate.
Confidence is uncalibrated. Current tests use fake advisors; no new live-Laya
accuracy claim is made.

## Local-only boundaries

- Reviewer identity is self-declared. There is no per-reviewer authentication or
  user access control in this UI; an optional shared API key can gate the
  backend, but it does not identify individual reviewers. Do not expose the API
  publicly or use real customer data.
- Memory text is rendered as text, not HTML. Raw snapshot inspection includes
  demo answer keys and retained historical content; it is not a redacted export.
- Delete means reversible forgetting. Summaries, history, and proposal reports
  may retain content. No permanent-erasure promise is made.
- Retrieve/filter approvals record a tested context snapshot; they do not write
  a persistent working-memory session.
- Automatic relevance ranking, save/skip policy, agent tools, and measured token
  budgets remain later roadmap work.

## Verification

```powershell
python -m pytest -q
cd frontend
npm test
npm run build
```

Days 35-37 verification: 321 backend tests and 18 frontend tests passed; the
TypeScript check and production build passed. A real localhost Vite-to-FastAPI
proxy check read all three gates, applied the clean synthetic proposal, and
rolled it back with feedback in an isolated temporary database.
Day 38 added `npm run test:e2e`: four Playwright Chromium tests against a
disposable synthetic database passed. The memory explorer, proposal detail,
and confirmation form passed the tested axe-core WCAG 2/2.1 A/AA rules;
desktop and mobile screenshots were inspected. This does not cover every
assistive technology or make the localhost API safe for public deployment.
The separate Agent workspace shows real retrieval/tool traces; see
[bounded memory agent](memory-agent.md).

Implementation references: [React with Vite](https://react.dev/learn/build-a-react-app-from-scratch),
[Vite setup](https://vite.dev/guide/), and [Vitest setup](https://vitest.dev/guide/).
