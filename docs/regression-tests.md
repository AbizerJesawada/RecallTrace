# Failure → Regression Test

Turn a reviewed memory-change failure into an immutable, reusable preservation
case. This is the first foundation for PromiseGuard, **not** automatic promise
extraction or proof of general correctness.

## Local review workflow

1. Open a saved proposal in the interactive review workspace. Find a changed
   answer, mismatched key, failed check, or failed model attempt with stored
   memory references.
2. Under **Failure → Regression Test**, choose **Capture regression test**.
   Review the frozen question, caller-supplied facts, memory IDs, versions, and
   supporting source content.
3. Enter a name, reviewer, reason, and independently checked expected answer (or
   missing-information result), with its source. The same key is used on both
   sides: this is an invariant you want future changes to preserve, not a key
   copied from the failing model's output.
4. Explicitly confirm and save. Saving performs no model inference or active
   memory mutation. It records the source proposal/task, snapshot/report hashes,
   original case, confirming principal, declared reviewer, reason, and timestamp.
5. Create a **new** proposal touching a referenced memory. Matching **active** tests are
   mandatory and run automatically alongside supplied cases. Their task IDs
   begin with `regression:` and appear in the usual comparisons and controls.
6. Review the result. Human approval is still necessary. Harmful/inconclusive
   reports cannot be applied. Adding a relevant test invalidates older pending
   previews, including legacy previews that recorded no regression suite.

Reviewer names remain self-declared. The authenticated API-key principal is
recorded separately. With authentication disabled, the principal is anonymous;
keep this workflow on localhost with synthetic data.

## API

- `POST /memory-proposals/{proposal_id}/regressions`: capture a source case;
  requires an unscoped workspace principal with `admin` action.
- `GET /regression-tests?memory_id=python-version&limit=50&offset=0`: list by
  memory dependency (omit `memory_id` to list all); requires unscoped `read`.
- `GET /regression-tests/{regression_id}`: read current effective test, complete
  revision history, current dependency snapshots, and their digest; unscoped `read`.
- `POST /regression-tests/{regression_id}/retire`: explicitly retire the reviewed
  active revision; unscoped `admin`.
- `POST /regression-tests/{regression_id}/reconfirm`: append a new active revision
  with a human-confirmed key and the reviewed current dependencies; unscoped `admin`.
- Listing includes active and retired tests by default. Optional `status=active`
  or `status=retired` filters before pagination without deleting history.
- Existing `POST /memory-proposals` automatically includes matching active cases.
  No caller-supplied skip flag or regression selection is available.

Capture body example (replace the proposal/task IDs with real synthetic ones):

```json
{
  "task_id": "library-setup",
  "name": "Keep the supported Python version",
  "reviewer": "local-reviewer",
  "reason": "Checked the original synthetic version requirement.",
  "expected": {
    "status": "answered",
    "answer": "Yes",
    "missing_information": null,
    "author": "local-reviewer",
    "source": "Synthetic requirement fixture"
  },
  "confirmed": true
}
```

`expected.author` must equal `reviewer`. Unknown fields, blank values,
unconfirmed captures, and contradictory keys are rejected. A source task can be
captured once; duplicates return `409`. Generated regression tasks cannot be
recaptured. Cases using custom project checkers are rejected until a reproducible
checker registry exists; saving only the answer must not silently drop their
checker contract. A missing source proposal returns `404`.

## Audited retirement and reconfirmation

Open **Manage test / history** on a saved-test card to load its latest revision
and current evidence. No model is called. The original capture is revision 1.

- **Retire test** removes this protection from *fresh* proposal runs. Enter a
  reviewer, reason, and explicit confirmation. Retirement is allowed even when
  a dependency has been forgotten; it does not erase the old key or evidence.
- **Reconfirm with new key** (or **Reactivate with new key** for a retired test)
  requires a separately entered expected answer/status and key source. Review
  every current dependency, including hidden references, before confirming.
  The same new key applies to baseline and candidate. The old key is never
  overwritten and is never silently used to fill the new-key form.
- Reconfirmation pins the current stored versions and subjects, including an
  explicitly unknown/null subject. It preserves the original question, facts,
  memory IDs, aliases, order, and visibility. Changes to those require a new
  captured case; this is not an unrestricted test editor.
- Missing/deleted current dependencies block reconfirmation until restored.
  A current-evidence digest prevents reconfirming if any reviewed content,
  version, metadata, or deletion state changes during review.
- Every mutation compares `expected_revision` and `expected_case_hash` with the
  latest test. Reconfirmation additionally requires
  `expected_dependencies_hash` from detail. A stale review returns `409`.
  Reload details and review again; the UI never automatically retries a write.
- Every lifecycle event records the declared reviewer, server-derived API-key
  principal, reason, timestamp, effective key, and hash-chain lineage. Reconfirmed
  revisions also freeze the actual dependency snapshots reviewed. Reads cross-check
  lifecycle revisions against their separately stored proposal-audit records, so
  losing only the final retirement/reconfirmation event cannot silently restore
  an older state. All prior revisions remain visible under **Immutable revision history**.

Both lifecycle requests contain `reviewer`, `reason`, `confirmed: true`,
`expected_revision`, and `expected_case_hash`. Reconfirmation additionally
contains `expected` in the capture-key format and `expected_dependencies_hash`.
Use values from the latest detail response, not a previously saved proposal.
The response is the updated detail/history. A repeated mutation with stale CAS
values returns `409`, rather than creating another event.

Any relevant retirement or reconfirmation makes older pending previews stale.
This remains true if the active suite becomes empty, a test is retired and then
reactivated with the same answer, or a capture is immediately retired during
inference. **Retiring a failed test does not change its old harmful report into
an approvable one. Create and run a fresh proposal.** Unrelated lifecycle changes
do not invalidate proposals outside that test's memory dependencies.

History is capped at 100 lifecycle events per test, in addition to its original
capture. Reaching the cap rejects further changes; no history is pruned. Retired
roots still count toward the 1,000-test library limit and source-task uniqueness.

## Replay semantics and safety boundaries

- Selection is by intersection between the operation's affected memory IDs
  (including summarization sources) and the saved case's references. It is not
  semantic discovery of every potentially affected decision.
- The question, facts, evidence aliases, visibility, and expected key remain
  frozen. Stored reference **versions** are rebound to current active versions.
  Original versions and content remain available through source lineage. The
  stored source subject (including an unknown/null subject) is pinned separately;
  current or proposed subject reassignment fails closed rather than silently
  applying a confirmed test to a different customer.
- Only mutations intersecting the original context are applied. Additional
  summarization sources are **not** silently injected into a confirmed case.
  If the summary target was not in that context, its content is not injected
  either: the removed source can therefore cause a conservative test failure.
- A hidden reference stays hidden in the baseline; retrieval exposes the target
  once, without duplicating an already-visible note. Update/delete/filter act
  only on evidence originally present. This tests the saved context, not the
  whole retrieval pipeline or live conversational state.
- Missing/deleted dependencies fail closed before inference. Changed versions
  are guarded again after inference and at approval. Restore an unavailable
  dependency before retesting; nothing is silently skipped.
- Frozen cases have integrity hashes. The bounded library and dependency index
  are verified before affected-case selection, so a lost index row cannot cause
  a test to be silently skipped. This local MVP permits up to 1,000 saved tests;
  exceeding the integrity-scan budget fails closed. The relevant suite is checked at both
  preview persistence and approval under SQLite's serialized writer lock, so a
  concurrent capture cannot leave a newly approved proposal untested. Proposal
  snapshots separately guard all relevant lifecycle heads (including retired
  tests) while only active tests consume the inference-case budget.
- The existing 20-case combined proposal budget and 120-second inference budget
  remain. Too many cases fail closed; reduce caller cases rather than silently
  dropping regressions. Three attempts per case include a no-change control.
- Keys are evaluation-only; they are not included in model task requests.
- Frozen review documents can span subjects. Subject-scoped keys are therefore
  denied access to **all** proposal and regression routes, even scoped admins.
  Agent runs with `proposal_cases` require the same unscoped workspace access;
  scoped retrieval/answer-only agent runs remain available. Action scopes alone
  do not authorize cross-subject documents.

## Current limitations

Tests and lifecycle events are append-only. There is no deletion or unrestricted
question/context editor. Check expected keys carefully: reconfirmation changes
the human evaluation contract, not the truth of the policy, and does not repair
active memory. Retirement deliberately removes protection; use a documented
reason and review the resulting coverage gap. Hashes detect accidental corruption
but do not provide authenticity against an administrator with direct host/database
access. Do not bypass a failing test through legacy direct admin CRUD. Production
defaults `RECALLTRACE_ENABLE_ADMIN_WRITES` to false and the preflight rejects
explicitly enabling that path; local development can still opt in for migration
and demo work. Those administrative writes remain outside proposal enforcement.

Snapshots and facts retain historical content, so saving is not privacy erasure.
A test does not authenticate its external source, validate its human answer key,
or cover unreferenced memories. Model variability can make results inconclusive.
Promise extraction, commitment lifecycle management, independent adjudication,
and a model-independent production safety guarantee are not implemented.

Schema revision 2 added `regression_tests` and `regression_memories`. Revision 3
adds `regression_lifecycle` without rewriting existing captures or proposals.
Existing captures remain active revision 1. Back up the database before restarting
on the new version; do not downgrade against a revision-3 database. Pending legacy
previews involving a saved regression must be rerun: they did not freeze lifecycle
heads. Previews with no relevant captured tests can still be reviewed normally.
