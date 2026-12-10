# Day 50 portfolio release audit

Status: **portfolio candidate, pushed and CI-verified**. The date does not waive
unchecked gates. The repository is on GitHub and the static showcase deploys to
GitHub Pages; the interactive API remains localhost-only. A release tag and
GitHub release should follow the remaining checks, not stand in for them.

The [draft release notes](release-notes-draft.md) are prepared but unpublished.

Day 51 added opt-in shared-key auth and per-process rate limits, SQLite
WAL/busy-timeout/foreign-key settings, normalized retrieval with a fresh v2
holdout, and agent/evaluation usage export. Day 53 added the Decision Dependency
Map, BM25 retrieval with match explanations, subject-scoped API keys, and two
further holdouts (a consumed v3 and a fresh blind v4). Day 54 added action
scopes, a shared SQLite limiter, auth-failure throttling, HTTPS/HSTS/host/payload
controls, and a [security guide](security.md). Day 55 added a non-root container
image, compose stack, TLS/systemd examples, fail-closed startup preflight, JSON
logging, and verified online backup/restore, documented in the
[deployment runbook](deployment.md). The current candidate adds human-confirmed
[regression preservation tests](regression-tests.md) with audited
retirement/reconfirmation, and disables legacy direct memory CRUD by default in
production so proposal and regression guards cannot be bypassed accidentally. The public-interactive gate below remains
open because a real identity provider, encryption at rest, managed Redis
failover, and an observed public HTTPS deployment are still absent. See
[Day 55 results](progress/day-55-results.md).

| Gate | Evidence / status |
| --- | --- |
| Static synthetic showcase | Built as isolated `frontend/dist-showcase/`; no API/model/database request in its browser test. Local packaged demo only. |
| Harmful, harmless, inconclusive examples | Three selectable recorded fixtures in the static showcase; interactive localhost browser tests cover blocking and review. |
| Later-session, expiry, protected summary, forget/restore | Separate backend tests and static explanations; these are not live actions on the static page. Reversible forget retains history/backups. |
| Source/version lineage, stale write, recovery | Local review and backend tests, browser stale-gate and API-outage tests; a second-machine recovery test remains unobserved. |
| Backend/frontend/browser automated checks | Locally: 542 backend, 96 frontend unit, seven normal browser and one isolated-build showcase browser checks passed; both builds, `ruff`, targeted `mypy`, `prettier --check`, and the regression lifecycle migration tests passed. Remote GitHub CI remains unobserved. |
| Dependency checks | Local `pip check`, `pip-audit --local` (after upgrading stale `pip`/`setuptools` and transitive `certifi`/`dnspython`), and production `npm audit` passed. `pip-audit` is now part of the `dev` extras so local and CI commands match. |
| Keyboard/mobile/automated accessibility | Chromium/axe checks pass locally. **Hands-on Narrator/NVDA remains unverified.** |
| Frozen held-out evaluation | Day 48 published in [evaluation-results](evaluation-results.md): retrieval 6/10 vs 8/10 target; live agent 7/12 vs 8/12 target. Day 51 normalized retrieval improved dev to P 0.643/R 1.0 and the inspected old holdout to P 0.833/R 1.0. The fresh sealed v2 holdout first ran at P 1.0/R 0.9, exposed a real `ship`-synonym bug, and scored P 1.0/R 1.0 after the fix; that post-fix run is no longer blind. Day 53's v3 first run was P 0.733/R 0.786 and 17/20, exposing possessive and `wrote` defects; the post-fix run is not blind. The fresh v4 first run was **P 0.722/R 1.000, 19/19 correct** with the deterministic oracle. A live granite4.2:8b v4 run scored **12/19 fixed, 11/19 agent** on exact match; adding a value-only output contract raised both to **16/19** without changing the rubric, leaving one format-only miss, one genuine temporal error, and one unstable invocation failure. Independent label adjudication is still missing. |
| Laya advisory | 12/12 raw harmful misses in holdout; safety floor preserved; untrusted optional signal. |
| Public interactive security | **Partially passed.** Opt-in shared-key auth, subject- and action-scoped keys (`RECALLTRACE_API_KEYS`), request limits with optional shared SQLite or Redis backends, auth-failure throttling, payload caps, HTTPS/HSTS enforcement, a host allowlist, request IDs, and hardening headers exist. Forwarded headers are trusted only from `RECALLTRACE_TRUSTED_PROXIES`, and Uvicorn proxy rewriting is disabled. A production-mode startup preflight refuses to run without auth, HTTPS, HSTS, a host allowlist, and a rate limit; a configured local run returned `426` for plaintext, `401` for a bad key, and `200` for an authenticated forwarded request. Still missing: a real identity provider/user accounts, encryption at rest, managed Redis failover, and an observed public HTTPS deployment. Do not publish the API or use real data. See the [security guide](security.md). |
| Deployment path | **Partially passed.** Non-root `Dockerfile`, `docker-compose.yml` with optional Ollama/TLS profiles, Caddy and systemd examples, JSON logging, `/health/live` and `/health/version`, and digest-verified online backup/restore tools exist. `docker compose config` passes locally. The image was built locally and a configured container passed strict preflight plus the direct-admin-write `403` check; the `container` CI job repeats the build and smoke test. See the [deployment runbook](deployment.md). |
| License/model attribution | MIT [`LICENSE`](../LICENSE) added; local model weights are not bundled. See the [setup inventory](setup-demo.md) for third-party attribution. |
| Short walkthrough and screenshots | [Walkthrough](walkthrough.md) and [screenshots](screenshots/README.md) use synthetic recorded data. |

Before a version tag or public release: create and configure a GitHub
repository, observe remote CI on the proposed commit, conduct independent
label review or clearly keep results exploratory, perform hands-on
screen-reader testing, and decide whether the missed portfolio-demo targets
are acceptable as published limitations. The source license is MIT.
The static site may be hosted without
exposing the API, but no live public deployment has been observed here.

This checklist is for a portfolio prototype, not a production certification.
