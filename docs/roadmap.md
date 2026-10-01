# RecallTrace roadmap after Day 26

This is a working plan, not a claim that every item is already built. Day 30
is a research-prototype milestone, Day 42 targets a usable **local** review
workflow, and Day 50 targets a portfolio-ready release. These are targets,
not deadlines that override failed tests or unfinished work.

## What exists now

- Versioned long-term memory with separate `active` and `candidate` branches;
  working-memory summaries have history and a rollback operation.
- API previews that compare answers before and after a proposed change. The
  task-neutral suite accepts several caller-supplied questions and evidence
  items, with optional exact answer keys and a conservative review gate.
- Source/version metadata and warnings for stale, conflicting, or unseen
  evidence. This metadata is supplied by the caller, not verified against an
  external source.
- Optional local Ollama answers and a separate Laya review-priority signal.
  The first live Laya check matched only 1 of 3 labelled examples; it marked a
  harmful change `low`. The deterministic gate still marked it `harmful`.

## Missing connections and capabilities

| Gap | Why it matters | Planned work |
| --- | --- | --- |
| Laya evaluation | A three-case smoke check cannot establish useful review priority. | Labelled cases, held-out comparison, safety floor; Days 27-28. |
| Model variability | Two model calls may disagree even without a memory change. | Repeated paired runs and a no-change control; Day 29. |
| Stored-memory bridge | Task previews currently use request-supplied evidence, not a snapshot read from the versioned memory store; stored-memory retrieval is not wired into the task flow. | Resolve stored versions into a frozen test input; Day 31. |
| Saved proposals and reports | A preview disappears after the API response, so a later reviewer cannot inspect the exact run. | Persist candidate, snapshot, model/config, and report IDs; Day 32. |
| Approval and general rollback | Memory CRUD and summary rollback exist, but there is no guarded approve/apply/rollback flow for a tested long-term change. Existing memory CRUD can write directly to `active`. | Human decision, version check, atomic apply, audit, rollback, and a clear policy for direct writes; Days 33-34. |
| Reviewer interface | No React/Vite application files exist yet. | Build comparison and review screens; Days 35-38. |
| Agent trace and usage | Preservation reports do not yet contain token use, tool calls, latency, or cost. There is no complete custom tool-calling agent loop. | Instrument providers, add a bounded agent loop and trace; Days 39-40. |
| Reproducible operation | The app creates tables at startup; no migration or CI workflow exists yet. | Migrations, CI, local setup and backup checks; Day 41. |
| Broader evidence | Automated tests often use fake providers; live task quality across domains is still mostly unknown. | Multi-domain end-to-end runs and honest result report; Day 42. |
| Public demonstration | There is no runnable public demo or recorded walkthrough yet. Local Ollama/Laya model weights make a permanently hosted live model optional rather than assumed. | Choose a safe demo mode, deploy or package it, and record a walkthrough; Days 43-47. |
| Release proof | There is no tagged release with a measured evaluation, setup guide, screenshots, and a final end-to-end checklist. | Documentation, reproducibility, CI, and release review; Days 44-50. |

## Day-by-day plan

- **Day 27:** Build a labelled dataset of harmful, inconclusive, and clean
  memory changes. Reserve a held-out portion; record Laya's confusion matrix,
  especially harmful cases labelled `low`.
- **Day 28:** Compare Laya question wording and local checkpoints on the
  development cases, then evaluate one selected setup on the held-out cases.
  Keep the deterministic `harmful` result urgent regardless of Laya's answer.
  Do not treat uncalibrated confidence as an approval threshold.
- **Day 29:** Add repeated before/after trials and a no-change control. Report
  answer variation separately from changes plausibly caused by memory.
- **Day 30:** Freeze a reproducible local demo and publish the measured
  limitations. This completes the research prototype, not the full product.
- **Day 31:** Read a specified long-term memory version into a preview and
  record the exact source version used. Reject mismatched or changed versions.
- **Day 32:** Save proposals, evidence snapshots, test reports, and model
  settings so a reviewer can reopen exactly what was tested.
- **Day 33:** Add human approve/reject actions. Applying a proposal requires a
  fresh version check and writes one new active version atomically. Decide how
  existing direct `active` CRUD is restricted or identified as an admin path.
- **Day 34:** Add long-term change rollback and an audit trail. Test races,
  repeated approvals, failed writes, and recovery.
- **Day 35:** Start the React/TypeScript/Vite application and connect it to the
  read-only proposal/report APIs.
- **Day 36:** Show the original and proposed memory, before/after answers,
  citations, warnings, and gate in one comparison view.
- **Day 37:** Add a review queue and explicit human actions. Show Laya as an
  experimental suggestion and highlight disagreement with the gate.
- **Day 38:** Test the UI flow, keyboard access, empty/error states, and the
  approve/rollback journey against a local API.
- **Day 39:** Capture real Ollama token counts and latency; distinguish a
  measured cost from an estimate. Include failures and retries.
- **Day 40:** Add a bounded tool-using agent path and record its tool calls so
  preservation tests can compare full task traces, not only final answers.
- **Day 41:** Add schema migrations and backend CI, document configuration, and test
  database backup/restore for the local installation.
- **Day 42:** Run end-to-end examples in at least two domains, record preliminary results
  and known limits, and align README claims with the working build.

## Portfolio release: Days 43-50

- **Day 43:** Fix the highest-impact failures found in the Day 42 end-to-end
  runs. Re-run those scenarios and keep their before/after evidence.
- **Day 44:** Add a repeatable one-machine setup and demo command, sample data,
  configuration examples, and troubleshooting for Ollama, Laya, and the
  database. Verify the setup from a fresh environment.
- **Day 45:** Extend CI to the frontend and release checks. Run weight-free tests on
  every change; keep large live-model evaluation as a separate documented run.
  Use [GitHub's Python CI guide](https://docs.github.com/en/actions/tutorials/build-and-test-code/python)
  when implementing the workflow.
- **Day 46:** Decide the showcase format and build it. A public static
  walkthrough with synthetic, precomputed reports is acceptable if always-on
  local-model hosting is impractical. If an interactive API is exposed, first
  design authentication, data isolation, request limits, and HTTPS. See
  [Vite's static deployment guide](https://vite.dev/guide/static-deploy.html)
  and [FastAPI deployment concepts](https://fastapi.tiangolo.com/deployment/concepts/).
- **Day 47:** Validate the published demo or packaged local demo from a clean
  browser and machine. Check every link, sample scenario, error state,
  screenshot, and rollback path. Do not present recorded output as live inference.
- **Day 48:** Publish a concise evaluation: labelled cases, harmful misses,
  false alarms, model variability, latency, token/tool usage where measured,
  and clear limits. Reproduce its numbers from committed scripts and data.
- **Day 49:** Write the final README and architecture explanation, take demo
  screenshots, record a short walkthrough, and prepare accurate resume bullets
  describing what was built and measured.
- **Day 50:** Run the release checklist, fix any blocking failure, tag a
  version, and publish a release with notes and links to the demo and
  evaluation. GitHub documents the
  [release process](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository).

The project is ready to showcase when someone can follow the setup guide or
open the demo, inspect a harmful and a harmless memory change, see the human
review and rollback path, and verify the published results. The backend and
frontend checks must pass in CI. The README must distinguish measured behavior
from plans and from prerecorded demo output. A date alone does not satisfy
these conditions.

## Beyond the portfolio release

If RecallTrace becomes a multi-user service, plan a separate production phase
for robust authentication, per-user data isolation, retention/deletion policy,
verified source connectors, deployment monitoring, and larger model
evaluations. A portfolio release does not imply production readiness.
