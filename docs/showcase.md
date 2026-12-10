# Static showcase and local review demo

The public-safe format is an isolated static walkthrough with synthetic,
precomputed examples. It performs **no API request, model inference, or
database write**. It is not the interactive review workspace.

## Build and verify locally

From `frontend/` with Node 22.12+ and dependencies installed:

```powershell
npm ci
npm run build:showcase
npm run test:showcase
npm run preview:showcase
```

Open `http://127.0.0.1:4173/` or `/showcase.html`. The isolated output is
`frontend/dist-showcase/`: `index.html`, `showcase.html`, and the showcase's
CSS/JS assets only. It can be copied to a static host after inspecting the
files. Do **not** publish the localhost API or the interactive review UI as an
unauthenticated public service. The isolated showcase is published at
[abizerjesawada.github.io/RecallTrace](https://abizerjesawada.github.io/RecallTrace/)
by the `pages.yml` workflow; the interactive API remains local.

The browser smoke test checks the recorded labels, three selectable cases,
navigation targets, keyboard skip link, mobile overflow, axe-core WCAG rules,
and same-origin asset loads without `/api` or decision requests. It does not
replace a hands-on screen-reader test. Screenshots are in [screenshots](screenshots/README.md).

## Local interactive workflow

Use [setup and demo instructions](setup-demo.md) and the seeded synthetic
review workspace. Its backend and database must remain on localhost. The
browser tests exercise a clean case, harmful and inconclusive gates, stale
version blocking, human feedback and approval, rollback, API outage recovery,
and mobile layout. These are separate from the static showcase.

The static page illustrates later-session retrieval, expiry exclusion,
protected summarization, and reversible forgetting. Those cards describe
tested expected behavior; clicking them does not run those operations.
Version history and backups retain forgotten content. There is no permanent
erasure feature or policy for real customer data.

## Publication boundary

No private records, local model weights, API credentials, or database files
belong in a static export. A future interactive public deployment needs
authentication, per-user authorization and isolation, request and inference
limits, HTTPS, restricted origins/admin writes, and a real-data retention
policy with security tests. Until then, use synthetic data on localhost only.
