# Day 36 - Memory and evidence explorer

- Show original/proposed text, baseline/candidate attempts, failed attempts,
  answers, missing facts, provider, citations, and exact-key/project-check results.
- Show evidence content with available source, subject, version, stale/proposed
  flags, warnings, summary sources, guard snapshots, and no-change controls.
- Derive visible-context additions/removals from frozen snapshots. Explicitly
  state that automatic selection reasons and agent traces are not recorded yet.
- Inspect active and forgotten version history by memory ID. Mark currently
  absent stored subject/validity metadata as unavailable.
- Render notes as text; a synthetic script-like note does not execute HTML.
  Optional absent sections show unknown/not-recorded states instead of success.

Verification: included in 18 passing frontend tests, 321 passing backend tests,
and a successful TypeScript/production build. No visual browser result is
claimed because browser automation was unavailable. Full browser and
accessibility verification remains Day 38.
