# RecallTrace roadmap and remaining work

This is a working plan, not a claim that every item is already built. Day 30
is a research-prototype milestone, Day 42 targets a usable **local** review
workflow, and Day 50 targets a portfolio-ready release. These are targets,
not deadlines that override failed tests or unfinished work.

Days 31-34 now provide the local stored-version review workflow described in
[memory review](memory-review.md). The full suite passed with 313 tests, and
the synthetic temporary-database demo exercised all six operations and
rollback. Automatic memory selection/ranking and the agent's own tool choices
remain later milestones.

## What exists now

- Versioned long-term memory with separate `active` and `candidate` branches;
  working-memory summaries have history and a rollback operation.
- API previews that compare answers before and after a proposed change. The
  task-neutral suite accepts several caller-supplied questions and evidence
  items, with optional exact answer keys and a conservative review gate.
- Source/version metadata and warnings for stale, conflicting, or unseen
  evidence. The new proposal workflow verifies stored row/version metadata;
  external source authenticity and caller-supplied answer keys remain unverified.
- Saved previews for add, update, multi-note summarization, delete, retrieve,
  and filter; baseline/candidate/no-change reports; human approve/reject;
  atomic application and rollback with fresh version checks and an audit trail.
- Optional local Ollama answers and a separate Laya review-priority signal.
  The first live Laya check matched only 1 of 3 labelled examples; it marked a
  harmful change `low`. The deterministic gate still marked it `harmful`.

## Capabilities and remaining gaps

| Gap | Why it matters | Planned work |
| --- | --- | --- |
| Laya evaluation | A three-case smoke check cannot establish useful review priority. | Labelled cases, held-out comparison, safety floor; Days 27-28. |
| Model variability | Two model calls may disagree even without a memory change. | Repeated paired runs and a no-change control; Day 29. |
| Stored-memory bridge | Exact-ID retrieval is wired into saved proposal tests; the older experimental task APIs still accept caller-supplied evidence. Automatic relevance ranking remains unbuilt. | Day 31 bridge implemented; agent retrieval choices and evaluation remain Days 40 and 42. |
| Trusted inputs and answer keys | Stored versions and declared key provenance are captured, but external source authenticity and key correctness are not independently established. | Days 31-32 implemented; independent evaluation cases remain Day 42. |
| Memory formation and retrieval quality | Current tests emphasize answer changes, not whether an agent saves useful facts, skips noise, retrieves relevant versions, or filters stale context. | Operation-specific cases in Days 31-32; agent choices and traces in Days 39-40; multi-domain evaluation in Days 42 and 48. |
| Saved proposals and reports | New proposals retain frozen inputs and reports. Exact replay still depends on available checkpoints and the matching project-check code. | Day 32 implemented, with unavailable model identity explicitly recorded as unknown. |
| Evidence-use correctness | Citation IDs and stale/conflict warnings do not prove that an answer follows from the cited text. A project-check regression test now covers a valid citation with an unsupported claim. | Day 32 example implemented; broader independent claim checks remain Day 42. |
| Approval and general rollback | The reviewed path now guards versions, state, and audit records atomically. Legacy memory CRUD is an identified local admin path that can be disabled. | Days 33-34 implemented; authenticated public review remains later deployment work. |
| Forgetting versus erasure | Tombstones, history, and saved proposal/report snapshots retain content for rollback. Permanent erasure is not implemented. | Day 34 semantics documented. Keep real customer data out of the demo until retention and erasure controls exist. |
| Reviewer interface | No React/Vite application files exist yet. | Build comparison and review screens; Days 35-38. |
| Agent trace and usage | Preservation reports do not yet contain token use, tool calls, latency, or cost. There is no complete custom tool-calling agent loop. | Instrument providers, add a bounded agent loop and trace; Days 39-40. |
| Input and inference bounds | New proposal inputs cap case counts and text sizes. The older task suite and model call duration still need consistent bounds. | Complete suite, timeout, and retry budgets before an interactive demo; Days 39-40 and 46. |
| Untrusted memory content | A synthetic misled-answer test confirms poisoned text cannot execute writes through the preview workflow. Live-model and tool-loop attacks remain untested. | Day 32 synthetic case implemented; attempted tool-bypass tests remain Day 40. |
| Reproducible operation | The app creates tables at startup; no migration or CI workflow exists yet. | Migrations, CI, local setup and backup checks; Day 41. |
| Broader evidence | Automated tests often use fake providers; live task quality across domains is still mostly unknown. | Multi-domain end-to-end runs and honest result report; Day 42. |
| Public demonstration | There is no runnable public demo or recorded walkthrough yet. Local Ollama/Laya model weights make a permanently hosted live model optional rather than assumed. | Choose a safe demo mode, deploy or package it, and record a walkthrough; Days 43-47. |
| Release proof | There is no tagged release with a measured evaluation, setup guide, screenshots, and a final end-to-end checklist. | Documentation, reproducibility, CI, and release review; Days 44-50. |

## Memory-lifecycle coverage for the remaining days

Decision preservation remains the safety test, but it is not the whole memory
system. Track these as separate capabilities across the remaining milestones:

- **Formation:** Did the agent save the useful fact, avoid irrelevant/private
  material, and retain its source, subject, and time/version metadata?
- **Retrieval and context:** Did it find the right memory, avoid stale or
  conflicting versions, and show why a note was included or filtered out?
- **Maintenance:** Test add, update, multi-item summarization, deletion,
  retrieval, filtering, and rollback independently. A passing update test does
  not certify summarization or selective forgetting.
- **Use:** Did the agent cite and correctly use the retrieved evidence? Compare
  task outcomes as well as retrieval quality and model/tool failures.

The evaluation design draws on [AgeMem's memory-tool actions](https://arxiv.org/abs/2601.01885)
and [MemoryAgentBench's retrieval, learning, long-range understanding, and
selective-forgetting dimensions](https://arxiv.org/abs/2507.05257). This is a
scoped local implementation, not a reproduction of either paper's training or
full benchmark.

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
- **Day 31 (implemented):** Read a specified long-term memory version into a preview and
  record the exact source version used. Reject mismatched or changed versions.
  Distinguish store-verified provenance from caller-supplied source labels.
  Define preview contracts for add, update, summarize, and delete; treat
  retrieve/filter as changes to visible context rather than stored writes.
- **Day 32 (implemented):** Save proposals, evidence snapshots, test reports, and model
  identity/checkpoint and prompt settings so a reviewer can reopen exactly
  what was tested. Record the source and author of expected answers; do not
  treat caller-supplied keys as independent ground truth. Add separate
  before/after and no-change cases for each operation, including lost summary
  exceptions, harmful deletion, irrelevant additions, stale retrieval, and
  instructions planted inside a memory item.
- **Day 33 (implemented):** Add human approve/reject actions. Applying a proposal requires a
  fresh version check and atomically writes new active versions for affected memories. Decide how
  existing direct `active` CRUD is restricted or identified as an admin path.
  Never treat a low Laya priority or unchanged answer as permission to apply.
- **Day 34 (implemented):** Add long-term change rollback and an audit trail. Test races,
  repeated approvals, failed writes, and recovery. Test selective forgetting
  and restoration separately from retrieval/filter previews. Document
  reversible forgetting versus permanent erasure and the retention policy;
  do not claim that a tombstone removes historical content.
- **Day 35:** Start the React/TypeScript/Vite application and connect it to the
  read-only proposal/report APIs. Show the operation type and whether that
  operation has its own passing preservation tests.
- **Day 36:** Show the original and proposed memory, before/after answers,
  citations, warnings, and gate in one comparison view. Also show which
  memories were retrieved, filtered out, or ignored and the available reason.
- **Day 37:** Add a review queue and explicit human actions. Show Laya as an
  experimental suggestion and highlight disagreement with the gate.
- **Day 38:** Test the UI flow, keyboard access, empty/error states, and the
  approve/rollback journey against a local API.
- **Day 39:** Capture real Ollama token counts and latency; distinguish a
  measured cost from an estimate. Include failures and retries. Add counts for
  memory writes, retrieval hits/misses, and context items used. Set and test
  suite-size, evidence-size, model-call timeout, and retry budgets.
- **Day 40:** Add a bounded tool-using agent path and record its tool calls so
  preservation tests can compare full task traces, not only final answers.
  Include bounded choices about what to save, retrieve, summarize, filter, or
  forget; do not allow an unreviewed tool call to bypass write safeguards.
  Test poisoned retrieved notes that attempt to redirect answers or tool use.
- **Day 41:** Add schema migrations and backend CI, document configuration, and test
  database backup/restore for the local installation.
- **Day 42:** Run end-to-end examples in at least two domains, record preliminary results
  and known limits, and align README claims with the working build. Measure
  save/skip decisions, retrieval relevance, stale/conflict handling, selective
  forgetting, and downstream answer quality separately. Include independent
  answer keys and cases where a citation is valid but the claim it supports
  is false or irrelevant.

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
  design authentication, data isolation, enforced request/inference limits,
  and HTTPS. Keep the demo synthetic-only unless a real-data policy and
  access controls have been implemented. See
  [Vite's static deployment guide](https://vite.dev/guide/static-deploy.html)
  and [FastAPI deployment concepts](https://fastapi.tiangolo.com/deployment/concepts/).
- **Day 47:** Validate the published demo or packaged local demo from a clean
  browser and machine. Check every link, sample scenario, error state,
  screenshot, and rollback path. Do not present recorded output as live inference.
- **Day 48:** Publish a concise evaluation: labelled cases, harmful misses,
  false alarms, model variability, latency, token/tool usage where measured,
  and clear limits. Include operation-by-operation memory tests and retrieval
  misses, rather than only before/after answer changes. Reproduce its numbers
  from committed scripts and data.
- **Day 49:** Write the final README and architecture explanation, take demo
  screenshots, record a short walkthrough, and prepare accurate resume bullets
  describing what was built and measured.
- **Day 50:** Run the release checklist, fix any blocking failure, tag a
  version, and publish a release with notes and links to the demo and
  evaluation. GitHub documents the
  [release process](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository).

The project is ready to showcase when someone can follow the setup guide or
open the demo, inspect a harmful and a harmless memory change, see the human
review and rollback path, and verify the published results. The demo should
also show at least one correct save/retrieval, one stale or irrelevant memory
excluded from context, and one selective-forgetting case. The backend and
frontend checks must pass in CI. The README must distinguish measured behavior
from plans and from prerecorded demo output. A date alone does not satisfy
these conditions.

## Beyond the portfolio release

If RecallTrace becomes a multi-user service, plan a separate production phase
for robust authentication, per-user data isolation, retention/deletion policy,
verified source connectors, deployment monitoring, and larger model
evaluations. A portfolio release does not imply production readiness.
