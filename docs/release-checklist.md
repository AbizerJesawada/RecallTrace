# Day 50 portfolio release audit

Status: **local candidate, not tagged or published**. The date does not waive
unchecked gates. There is no GitHub remote or public demo URL in this local
repository. A release tag or GitHub release should follow the remaining checks,
not stand in for them.

The [draft release notes](release-notes-draft.md) are prepared but unpublished.

| Gate | Evidence / status |
| --- | --- |
| Static synthetic showcase | Built as isolated `frontend/dist-showcase/`; no API/model/database request in its browser test. Local packaged demo only. |
| Harmful, harmless, inconclusive examples | Three selectable recorded fixtures in the static showcase; interactive localhost browser tests cover blocking and review. |
| Later-session, expiry, protected summary, forget/restore | Separate backend tests and static explanations; these are not live actions on the static page. Reversible forget retains history/backups. |
| Source/version lineage, stale write, recovery | Local review and backend tests, browser stale-gate and API-outage tests; a second-machine recovery test remains unobserved. |
| Backend/frontend/browser automated checks | Locally: 363 backend, 18 frontend unit, five normal browser and one isolated-build showcase browser checks passed; both builds passed. Remote GitHub CI remains unobserved. |
| Dependency checks | Local `pip check` and production `npm audit` passed. A current `pip-audit` rerun was unavailable in this venv; see the earlier [Day 45 audit](progress/day-45-results.md). |
| Keyboard/mobile/automated accessibility | Chromium/axe checks pass locally. **Hands-on Narrator/NVDA remains unverified.** |
| Frozen held-out evaluation | Published in [evaluation-results](evaluation-results.md). Retrieval 6/10 vs 8/10 target; live agent 7/12 vs 8/12 target. Independent label adjudication missing. |
| Laya advisory | 12/12 raw harmful misses in holdout; safety floor preserved; untrusted optional signal. |
| Public interactive security | **Not passed.** No auth, per-user isolation, request limits or HTTPS deployment. Do not publish the API or use real data. |
| License/model attribution | See [setup inventory](setup-demo.md); local model weights are not bundled. **The project has no `LICENSE` file yet; the owner must choose terms before a public reusable release.** |
| Short walkthrough and screenshots | [Walkthrough](walkthrough.md) and [screenshots](screenshots/README.md) use synthetic recorded data. |

Before a version tag or public release: create and configure a GitHub
repository, observe remote CI on the proposed commit, conduct independent
label review or clearly keep results exploratory, perform hands-on
screen-reader testing, and decide whether the missed portfolio-demo targets
are acceptable as published limitations. Choose the project's source license.
The static site may be hosted without
exposing the API, but no live public deployment has been observed here.

This checklist is for a portfolio prototype, not a production certification.
