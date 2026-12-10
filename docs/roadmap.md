# RecallTrace roadmap and remaining work

This is a working plan, not a claim that every item is already built. Day 30
is a research-prototype milestone, Day 42 targets a usable **local** review
workflow, and Day 50 targets a portfolio-ready release. These are targets,
not deadlines that override failed tests or unfinished work.

## Locked scope baseline

Locked on 2026-10-02 after the final scope review. Days 35-50 below are the
agreed portfolio-release scope. Do not add unrelated features or remove
promised capabilities without an explicit user-approved scope change.
Implementation details may change when tests or experiments provide evidence;
record the reason and preserve the acceptance criteria. Safety fixes and
prerequisites are part of implementation, not permission to expand the product.
Locking this plan does not guarantee completion by a date or certify code that
has not been built and tested.

User-approved amendment on 2026-10-03: broaden Laya's advisory evaluation
across the six memory operations in Days 42 and 48. This does not expand its
authority or replace any existing milestone. Day 38's visual browser and full
accessibility verification remain required and unchanged.

Days 31-34 now provide the local stored-version review workflow described in
[memory review](memory-review.md). The full suite passed with 313 tests, and
the synthetic temporary-database demo exercised all six operations and
rollback. Automatic memory selection/ranking and the agent's own tool choices
remain later milestones.

Days 35-37 now provide the local review frontend and API extensions described
in [review UI](review-ui.md). Verification: 321 backend tests, 18 frontend tests,
TypeScript/production build, and an isolated localhost proxy/API smoke check.
Visual browser automation was unavailable in the Day 35-37 session; the
browser/accessibility checks were scheduled for Day 38. These updates record
implementation status, not a scope change.

Days 38-41 now have a local implementation and verification record in
[Day 41 results](progress/day-41-results.md). Browser, frontend and backend
checks passed locally. CI is configured but has not yet been observed on a
remote runner. The lexical retriever and bounded agent have explicit limits;
At that point, Day 42's multi-domain evaluation had not started.

Days 42-45 now have a synthetic development evaluation, local demo setup,
retrieval repair, and expanded quality workflow. See
[evaluation protocol](evaluation-protocol.md) and
[Day 45 results](progress/day-45-results.md). The full lifecycle evaluation is
**not complete**: labels lack independent adjudication, the final holdout is
not prepared, and the live pilot is small. Remote CI, a clean-machine install,
and hands-on screen-reader verification remain unobserved. These are tracked
requirements, not scope removals.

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
- A local bounded memory agent can retrieve current versions by lexical rank,
  decide to answer or skip, and propose selected facts for human review. Its
  traces and proposed writes still need the Day 42 multi-domain assessment.

## Capabilities and remaining gaps

| Gap | Why it matters | Planned work |
| --- | --- | --- |
| Laya evaluation | Early synthetic results do not establish useful review priority across the memory lifecycle. | Keep Days 27-28 results; add operation-stratified advisory evaluation, rule-based comparison, harmful misses, false alarms, disagreement, latency, and failures in Days 42 and 48. |
| Model variability | Two model calls may disagree even without a memory change. | Repeated paired runs and a no-change control; Day 29. |
| Stored-memory bridge | Exact-ID proposal tests and a new lexical current-version retriever exist. The older experimental task APIs still accept caller-supplied evidence. Semantic relevance and larger-scale quality are unmeasured. | Day 39 lexical retrieval and Day 40 tool choices implemented locally; evaluate relevance and agent choices on Days 42 and 48. |
| Trusted inputs and answer keys | Stored versions and declared key provenance are captured, but external source authenticity and key correctness are not independently established. | Days 31-32 implemented; independent evaluation cases remain Day 42. |
| Memory formation and retrieval quality | A narrow save/skip heuristic and current-version retrieval have synthetic tests. Their usefulness across conversations and domains remains unknown. | Operation-specific cases in Days 31-32; agent tools in Days 39-40; multi-domain evaluation in Days 42 and 48. |
| Saved proposals and reports | New proposals retain frozen inputs and reports. Exact replay still depends on available checkpoints and the matching project-check code. | Day 32 implemented, with unavailable model identity explicitly recorded as unknown. |
| Evidence-use correctness | Citation IDs and stale/conflict warnings do not prove that an answer follows from the cited text. A project-check regression test now covers a valid citation with an unsupported claim. | Day 32 example implemented; broader independent claim checks remain Day 42. |
| Approval and general rollback | The reviewed path now guards versions, state, and audit records atomically. Legacy memory CRUD is an identified local admin path that can be disabled. | Days 33-34 implemented; authenticated public review remains later deployment work. |
| Forgetting versus erasure | Tombstones, history, and saved proposal/report snapshots retain content for rollback. Permanent erasure is not implemented. | Day 34 semantics documented. Keep real customer data out of the demo until retention and erasure controls exist. |
| Reviewer interface | Local React/Vite comparison, memory explorer, feedback and reviewed actions have passed synthetic Playwright and targeted axe-core scans. Broader assistive-technology coverage remains open. | Days 35-38 implemented locally; Day 47 clean-machine validation remains. |
| Agent trace and usage | The bounded agent records tool traces and measured latency; available Ollama token counts are recorded in new attempt metrics. Cost is not measured and older reports are unchanged. | Days 39-40 locally implemented; assess tool-choice quality on Day 42. |
| Input and inference bounds | Proposal and older task inputs are capped. The agent has step, model-call, scan and context limits; Ollama has per-call transport timeouts. A synchronous external provider that ignores deadlines cannot be forcibly interrupted. | Days 39-40 bounded local path; tighten isolation and public-service limits before any interactive deployment on Day 46. |
| Untrusted memory content | Synthetic poisoned-note and forbidden-tool attempts cannot bypass reviewed writes. A live-model red-team run and broad attack coverage remain open. | Day 32 and Day 40 synthetic checks implemented; broader live tests and limitations in Days 42 and 48. |
| Reproducible operation | SQLite revisioned migration, explicit online backup/restore and backend CI workflow exist. The remote workflow has not been observed. | Day 41 locally verified; fresh setup and broader CI remain Days 44-45. |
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

### Explicit lifecycle deliverables (not just memory-change tests)

These are remaining implementation goals, not capabilities already completed:

| Capability | Deliverable and example | Acceptance evidence | Days |
| --- | --- | --- | --- |
| Select what to remember | A bounded save/skip policy proposes saving an order's delivery date, but skips greetings, duplicates, and unnecessary private details. Writes still require the reviewed path. | Labelled useful/noisy/private examples; measure useful facts saved and unnecessary facts saved separately. | 40, 42, 43 |
| Organize and connect facts | Attach subject/order, source, time, and version metadata; distinguish different customers and orders rather than mixing their notes. | Wrong-subject and duplicate-fact tests; trace each included memory to its stored version. | 39-40, 42 |
| Retrieve relevant memory | Add relevance-based retrieval over stored notes with subject and version filters, not only exact-ID lookup. A query for ORDER-003 must not use ORDER-002's delivery date. | Labelled relevant-note sets; report precision/recall at the configured retrieval limit, missed facts, and stale/wrong-subject inclusions. | 39-40, 42, 48 |
| Build bounded context | Select and deduplicate retrieved facts within an explicit context budget; log why each note was included or excluded. | Distractor-heavy and budget-boundary cases; report relevant facts retained, context size, and downstream answer quality. | 39-40, 42 |
| Handle conflicts and missing sources | Detect conflicting dates, stale policies, and unavailable source references; surface uncertainty rather than silently picking a convenient fact. | Conflict, stale-version, and unavailable-source examples with explicit warnings or requests for information. Source metadata is not proof of authenticity. | 40, 42-43 |
| Maintain each memory operation | Exercise add, merge through a reviewed summarization/update proposal, update, summarize, forget, retrieve, filter, and restore independently. | Operation-specific end-to-end cases, including a summary that must retain an exception and forgetting that must not erase unrelated facts. | 40, 42-43, 48 |
| Decide when to use memory | Let the bounded agent choose when to save, retrieve, or skip a memory tool, and record those choices. | Compare a no-memory path, fixed retrieval, and agent-selected retrieval on the same labelled tasks; count unnecessary calls and failures. | 40, 42, 48 |
| Freshness and expiry | Distinguish when a note was recorded from when its facts are valid; support validity bounds and expiry without silently erasing history. | Boundary-date, expired-note, and explicitly unknown-validity cases. | 39-42 |
| Conversation-to-long-term transfer | Propose useful facts from working memory for reviewed long-term storage, preserving original message/source references. | Useful/noisy/private extraction cases and traceable promotion after approval. | 40-42 |
| Across-session continuity | Retrieve approved facts in a later session under the correct subject scope. | Restart and new-session cases; another subject's facts must not enter context. Subject filters are not authentication. | 40-42 |
| Search consistency | Keep retrieval aligned with approved updates, forgetting, and rollback, including any derived search index or cache. | Old content is not returned as current; rebuild/recovery tests if an index exists. | 39-41 |
| Repeated summarization | Preserve exceptions, dates, and lineage through several rounds of summary and compaction. | Multi-round summaries compared against original facts, with omissions and contradictions reported separately. | 42-43 |
| Memory growth | Measure retrieval latency, context quality, and storage growth with hundreds/thousands of synthetic distractors. | Reproducible size tiers and performance measurements on documented hardware. | 43, 48 |
| Reviewer feedback | Save structured rejection/correction reasons without treating them as automatic ground truth or training. | Feedback attached to proposal/version; recurring failure categories reported without sensitive text in logs. | 37, 43, 48 |

Use a shared end-to-end example: the agent saves ORDER-003's delivery date,
later retrieves that date and the applicable policy, excludes another order's
date and an outdated policy, then answers with the correct evidence. Repeat
with noise, a conflicting date, a missing source, and selective forgetting.
Keep both memory-quality measurements and answer-preservation measurements;
one cannot substitute for the other. Include a second non-shopping domain.

The evaluation design draws on [AgeMem's memory-tool actions](https://arxiv.org/abs/2601.01885)
and [MemoryAgentBench's retrieval, learning, long-range understanding, and
selective-forgetting dimensions](https://arxiv.org/abs/2507.05257). This is a
scoped local implementation, not a reproduction of either paper's training or
full benchmark.

### Broader Laya advisory evaluation

This is planned evaluation work, not a claim that Laya has improved reliability.
Keep its role limited to optional review-priority advice:

- Prepare clean, harmful, and inconclusive cases for **add, update, summarize,
  delete, retrieve, and filter**, across the two evaluation domains. Document
  labels and their evidence before inference. Distinguish heuristic labels from
  independently assessed outcomes; a deterministic gate is not ground truth.
- Compare raw Laya priority, a documented rule-based priority baseline, and
  Laya plus the deterministic safety floor on the same cases. Select checkpoint
  and question settings on development cases only, then freeze them before
  evaluating untouched held-out cases.
- Report harmful cases labelled low or medium, unnecessary high-priority
  warnings on clean cases, and disagreements with the deterministic gate in
  both directions. Include confusion matrices, sample counts, operation/domain
  breakdowns, and raw versus effective priority; the safety floor must not hide
  raw Laya misses.
- Measure cold-start and subsequent inference latency, unavailable models,
  timeouts, invalid replies, and other failures. Keep confidence explicitly
  uncalibrated; do not turn it into an approval threshold.
- Save reproducible evaluation artifacts with checkpoint/question settings,
  labels, gate, raw/effective priority, latency, and errors. Keep fake-provider
  and live-model evidence separate. Aggregate-flag input tests priority advice,
  not whether Laya independently understands the underlying memory text.
- Test that disagreement or model failure cannot weaken the gate or authorize
  a write. Show those states clearly in the UI. Publish weak or negative results
  honestly and retain the option to disable Laya advice.

Laya does not choose which facts to remember, control agent tools, approve
memory changes, or train from feedback. Adding those roles requires a separate
scope decision. The existing memory-selection and tool-loop milestones remain
independent of this advisory evaluation.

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

## Remaining implementation: Days 35-42

Days 35-41 have local implementation and checks noted below; later items remain planned.
Existing features remain in scope.
Each day ends with tests, a progress record, and an updated list of unresolved
items. Overlapping work can continue across days; do not silently mark a
feature complete because its scheduled day has passed.

Dependency order matters: land the metadata schema migration before persisting
new subject/validity fields or running retrieval against an existing database,
even if that prerequisite is pulled forward from Day 41. Add required API
contracts before the UI uses them. Establish retrieval/context interfaces
before wiring agent tools. Once the agent path exists, revisit the UI to expose
its real traces; do not fabricate trace data to finish the earlier UI milestone.

- **Day 35 (implemented) - Frontend foundation:** Start React/TypeScript/Vite, connect to
  read-only memory/proposal/report APIs, and show version history, operation
  types, and operation-specific test coverage. Add loading, empty, and failure
  states. Verify the frontend build and API contracts.
- **Day 36 (implemented) - Memory and evidence explorer:** Show original/proposed content,
  before/after answers, citations, warnings, and review gate. Expose source,
  subject, version, and context inclusion/exclusion information where available;
  explicitly mark unavailable metadata. Trace summaries to their source notes.
  Test rendering of incomplete and failed reports.
- **Day 37 (implemented) - Review queue and feedback:** Add explicit approve, reject, and
  rollback actions with pending/stale/error states. Capture structured human
  rejection/correction reasons and optional comments linked to the proposal.
  Show Laya as experimental advice, including disagreement and unavailable
  results; it cannot authorize writes. Test duplicate actions and version races.
- **Day 38 (implemented locally) - Complete UI workflow:** Test keyboard access, error recovery,
  history, feedback, approval, and rollback against a local API. Add browser
  end-to-end tests and clearly label synthetic, live, and prerecorded output.
  Recheck that UI actions cannot bypass server-side gates.
- **Day 39 (implemented locally) - Retrieval, context, and measurement:** Implement relevance-ranked
  retrieval with subject/version filtering and labelled relevance cases.
  Introduce explicit validity/expiry metadata, with a migration plan for
  existing notes and unknown validity; creation time is not validity time.
  Build deduplicated context within an explicit budget and trace exclusions.
  Test search/cache consistency after update, forget, and rollback; if using a
  derived index, define atomic invalidation or version validation and rebuilding.
  Capture real tokens, latency, retries, failures, retrieval hits/misses, and
  context size. Label estimated costs separately. Enforce suite, evidence,
  tool-call, timeout, and retry budgets. Exact-ID lookup is not relevance ranking.
- **Day 40 (implemented locally) - Bounded memory-using agent:** Connect retrieval/context to a bounded
  tool loop. Implement save/skip choices, duplicate detection, conflict and
  unavailable-source handling, and reviewed proposals for add, update, merge,
  summarize, and forget. Promote useful working-memory facts to long-term
  proposals with original-message lineage; retain human approval for writes.
  Support later-session retrieval under explicit subject scope and trace tool
  choices, including unnecessary calls. Test poisoned notes and tool-bypass
  attempts. Subject scoping does not establish user authentication.
  Define fact-ingestion contracts: preserve origin, distinguish reported claims
  from verified facts, validate malformed inputs, and surface ambiguous subject
  references instead of attaching them to a guessed person/order. Do not invent
  an external-source verification connector or claim unverified text is trusted.
- **Day 41 (implemented locally) - Durable lifecycle and CI:** Add schema migrations, including the
  new memory metadata, and backend CI. Test upgrades of existing databases,
  backup/restore, restart/new-session continuity, expiry boundaries, and
  index/cache recovery. Preserve review/audit invariants through failures.
  Document configuration and retention across memory history, summaries,
  proposals, indexes, and backups. Reversible forgetting is not permanent erasure.
- **Day 42 - Full lifecycle evaluation:** Run at least two domains with
  independently prepared answer keys and labelled relevant facts. Test
  learn -> reviewed save -> later-session retrieve -> build context -> answer
  -> correction -> exclude old version -> selective forget -> restore.
  Add distractors, wrong subjects, conflicts, missing sources, expiry, and
  multiple rounds of summarization. Evaluate each operation independently.
  Compare no-memory, fixed-retrieval, and agent-selected paths under matching
  budgets. Report useful/noisy facts saved, retrieval precision/recall at the
  chosen limit, context omissions, tool choices, evidence-use correctness,
  answer quality, and failures separately. Record preliminary limitations.
  Include no-relevant-memory and genuinely unanswerable tasks, paraphrased
  queries, reordered evidence, and multi-step questions requiring more than one
  fact. A model must abstain when evidence is insufficient, not retrieve a
  loosely related note and guess. Freeze datasets, scoring rules, and acceptance
  thresholds before the final evaluation; report uncertainty and invalid runs.
  Build and run the broader Laya advisory pilot described above: cover all six
  operations, compare raw advice with the rule-based baseline and safety floor,
  and record disagreement, harmful misses, false alarms, latency, and failures.
  Add gate-invariance and unavailable-advisor regression tests. Freeze selected
  settings for the Day 48 held-out evaluation; do not promise model improvement.

## Portfolio release: Days 43-50

- **Day 43:** Fix the highest-impact failures found in the Day 42 end-to-end
  runs. Re-run those scenarios and keep their before/after evidence.
  Include repeated-summary degradation and reviewer-feedback categories.
  Add reproducible retrieval/storage tests at hundreds and thousands of
  synthetic notes; record latency and quality rather than assuming scalability.
- **Day 44:** Add a repeatable one-machine setup and demo command, sample data,
  configuration examples, and troubleshooting for Ollama, Laya, and the
  database. Verify the setup from a fresh environment.
  Include database migration, index rebuild where applicable, demo reset,
  backup/restore, and machine/model requirements. Keep reset targets explicit
  and synthetic-only; do not delete a user's database as a setup shortcut.
  Inventory code, model, and dataset licenses and attribution requirements.
  Do not bundle model weights or third-party data unless redistribution is
  permitted; otherwise document separate downloads and their requirements.
- **Day 45:** Extend CI to the frontend and release checks. Run weight-free tests on
  every change; keep large live-model evaluation as a separate documented run.
  Include API contracts, browser end-to-end tests, migration/recovery tests,
  lifecycle regressions, and dependency/security checks. Pin evaluation
  configuration and keep development cases separate from held-out cases.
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
  Make privacy and exposure a release decision: define what export/logging
  includes, restrict origins and admin writes, and test authorization/isolation
  if exposing an interactive API. If those checks are unfinished, publish only
  the static synthetic showcase or a packaged localhost demo.
- **Day 47:** Validate the published demo or packaged local demo from a clean
  browser and machine. Check every link, sample scenario, error state,
  screenshot, and rollback path. Do not present recorded output as live inference.
  Demonstrate later-session remembering, conflict/expiry handling, a protected
  summary, and forgetting with its retention warning. Verify source/version
  lineage, cancellation/timeouts, and recovery when a model is unavailable.
- **Day 48:** Publish a concise evaluation: labelled cases, harmful misses,
  false alarms, model variability, latency, token/tool usage where measured,
  and clear limits. Include operation-by-operation memory tests and retrieval
  misses, rather than only before/after answer changes. Reproduce its numbers
  from committed scripts and data.
  Publish multi-session, repeated-summary, expiry, memory-growth, and
  tool-choice results. Summarize reviewer-feedback categories without claiming
  feedback trained a model. Separate fake-provider and live-model results;
  report sample counts, failed runs, and Laya's harmful misses and calibration
  limitations. Do not select new settings on the final held-out evaluation.
  Run the frozen broader Laya setup on untouched held-out cases across all six
  operations. Publish raw and safety-floor results alongside the rule-based
  baseline, including disagreements, harmful misses, false alarms, latency,
  failure counts, and operation/domain sample sizes. Preserve the gate even
  when Laya disagrees; do not claim effectiveness from the safety floor alone.
- **Day 49:** Write the final README and architecture explanation, take demo
  screenshots, record a short walkthrough, and prepare accurate resume bullets
  describing what was built and measured.
  Explain the entire lifecycle, security boundaries, reproducibility limits,
  and which checks are domain-specific. State that AgeMem-inspired tools do
  not reproduce its reinforcement-learning training.
- **Day 50:** Run the release checklist, fix any blocking failure, tag a
  version, and publish a release with notes and links to the demo and
  evaluation. GitHub documents the
  [release process](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository).
  Audit every promised feature against implementation and test evidence.
  Publish any unresolved limitation explicitly; an unchecked release gate
  remains unfinished even on Day 50. This milestone is a portfolio release,
  not a claim of production readiness or general agent-memory reliability.

The project is ready to showcase when someone can follow the setup guide or
open the demo, inspect a harmful and a harmless memory change, see the human
review and rollback path, and verify the published results. The demo should
also show at least one correct save/retrieval, one stale or irrelevant memory
excluded from context, and one selective-forgetting case. The backend and
frontend checks must pass in CI. The README must distinguish measured behavior
from plans and from prerecorded demo output. A date alone does not satisfy
these conditions.

### Release acceptance checklist

- Useful facts can be selected from conversation and proposed with source
  lineage; noisy/private material and duplicates have explicit test cases.
- Approved facts survive restart and later sessions within the correct scope.
- Retrieval/context tests cover relevance, wrong subjects, conflicts, expiry,
  stale versions, missing sources, and bounded context with exclusion reasons.
- Add, update, merge, summarize, retrieve, filter, forget, and restore have
  separate end-to-end evidence. Multi-round summaries are checked against
  original facts, not only the preceding summary.
- Stored memory and derived retrieval state agree after application, forgetting,
  rollback, and recovery. Retention and absence of permanent erasure are clear.
- Agent traces show when it saves/retrieves/skips memory, with enforced budgets
  and no unreviewed writes; poisoned-memory/tool-bypass tests run.
- Human review, feedback, approval, rollback, UI accessibility, migrations,
  backup/recovery, setup, and backend/frontend CI are verified.
- Reviewed failures can be captured as immutable regression tests; active tests
  rerun automatically for affected proposals, lifecycle changes are audited, and
  legacy direct memory CRUD is disabled by default in production.
- Measured multi-domain quality and scale results are reproducible, with failed
  runs and model limitations reported. Laya remains advisory.
- Laya evaluation covers all six operations and reports raw versus effective
  priority, rule-based comparison, harmful misses, false alarms, disagreements,
  latency, and failures. Tests prove advice cannot weaken gates or permit writes.
- The showcase is synthetic/local or static unless interactive deployment
  security gates have passed. Resume claims match measured capabilities.
- Ingestion preserves origin and uncertainty; ambiguous subjects are not
  silently guessed. Unanswerable/no-relevant-memory cases test abstention.
- Evaluation scoring and thresholds were fixed before final held-out runs;
  release materials include applicable licenses and research attribution.

Model training remains a separate research extension, not a hidden Day 50
requirement. Collecting feedback or changing prompts is not model training;
adding actual training needs its own dataset, compute budget, and evaluation.

## Beyond the portfolio release

If RecallTrace becomes a multi-user service, plan a separate production phase
for robust authentication, per-user data isolation, retention/deletion policy,
verified source connectors, deployment monitoring, and larger model
evaluations. A portfolio release does not imply production readiness.
