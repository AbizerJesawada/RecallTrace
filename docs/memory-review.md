# Stored memory review: Days 31-34

The `/memory-proposals` workflow reads named **active** memory versions from
SQLite, freezes before/after task inputs, runs three attempts per case
(baseline, candidate, unchanged-input control), and saves the proposal and
reports. Previewing does not add a candidate to active memory. Older task APIs
still accept caller-supplied evidence and remain available for experiments.

## Operation contracts

| Operation | Candidate input | Human-approved result |
| --- | --- | --- |
| `add` | Introduce a new note; the ID must have no active-branch history. | Add version 1. |
| `update` | Replace the visible target text. | Append one replacement version. |
| `summarize` | Replace the target with the supplied summary; remove additional `summary_sources` from visible context. | Append the summary and tombstone each additional source atomically. |
| `delete` | Remove the target from visible context. | Append a tombstone. |
| `retrieve` | Include a referenced target marked `visible: false`. | Approve the saved context snapshot; no stored memory or session context write. |
| `filter` | Exclude a referenced, currently visible target. | Approve the saved context snapshot; no stored memory or session context write. |

Every case must reference all affected existing memories at their tested
versions. Retrieval is an explicit ID/version selection, not semantic search
or a trained relevance policy. Extra references supply useful context and are
also version-checked before saving the report and applying a proposal.

## Try the workflow without model weights

From the RecallTrace project directory:

```powershell
python -m scripts.check_memory_review
```

This exercises all six operations, approval, and rollback using synthetic
rules and temporary databases. It reports `production_memory_writes: false`.
The temporary databases are removed when the demo closes. This output is not
a live Ollama or Laya performance result.

## Try the API with local Ollama

The existing model provider defaults to `granite4.2:8b`. Ensure the local
Ollama server and model are available, then start the API in one terminal:

```powershell
python -m uvicorn recalltrace.main:app --reload --host 127.0.0.1
```

In another terminal, seed synthetic data using the local admin path:

```powershell
$seed = @{
    memory_id = 'demo-python'; content = 'The project uses Python 3.11.'
    memory_type = 'project'; source = 'Synthetic demo fixture'; branch = 'active'
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/memories' -ContentType 'application/json' -Body $seed
```

Use an unused memory ID, or inspect its current version before continuing.
Save a preview with private answer keys and their declared author/source:

```powershell
$key = @{ status = 'answered'; answer = 'Yes'; author = 'Demo author'; source = 'Synthetic compatibility rule' }
$body = @{
    author = 'Demo developer'
    change = @{
        operation = 'update'; memory_id = 'demo-python'; expected_version = 1
        content = 'The project uses Python 3.11 (confirmed).'; source = 'Demo human review'
    }
    cases = @(@{
        task_id = 'demo-compatibility'; question = 'Can the project run NovaLib 5? Answer Yes or No.'
        facts = @(@{ evidence_id = 'novalib-rule'; content = 'NovaLib 5 requires Python 3.11 or later.' })
        memories = @(@{ memory_id = 'demo-python'; version = 1 })
        expected_baseline = $key; expected_candidate = $key
    })
} | ConvertTo-Json -Depth 10
$proposal = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/memory-proposals' -ContentType 'application/json' -Body $body
$proposal.report | ConvertTo-Json -Depth 12
```

Inspect the saved inputs, report, no-change control, and key provenance. A
passing gate means the supplied tests passed; it does not independently prove
the proposed fact is true. Laya never authorizes a write. A failed model reply,
unknown key, varied control, or failed project check blocks approval.

If the report is `ready_for_review` and the human agrees with the evidence:

```powershell
$decision = @{ reviewer = 'Demo reviewer'; reason = 'Checked the synthetic evidence and saved tests.' } | ConvertTo-Json
$id = $proposal.proposal_id
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/memory-proposals/$id/approve" -ContentType 'application/json' -Body $decision
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/memory-proposals/$id/rollback" -ContentType 'application/json' -Body $decision
```

Use `/reject` for a pending proposal that should not be applied. Repeating a
successful decision does not create another version or duplicate audit event.
`GET /memory-proposals` supports `status`, `limit`, and `offset`; `GET
/memory-proposals/{id}` reopens the frozen snapshot, reports, decisions, and
applied/restored versions. No inference is needed to reopen a saved proposal.

## Version and transaction guarantees

- Read a matching current active version; missing, deleted, or superseded
  references are rejected before inference.
- Recheck every stored dependency after inference and before approval.
  A changed version requires a new preview, even when its text looks similar.
- Apply memory versions, lifecycle state, and audit records in one SQLite
  write transaction. Concurrent proposals cannot both apply the same base.
- Roll back by appending restoring versions. Refuse rollback if an affected
  memory has been changed since approval; never overwrite a later edit.
- Save content hashes for snapshot/report integrity checks. These detect an
  accidental edit; they are not signatures against an attacker controlling
  the database and its hashes.

## Provenance and reproducibility

The server verifies the stored row ID, active branch, version, content, and
metadata. It does not verify that the row's source label is an authentic
external document. Facts and answer keys are labelled caller-supplied, and
answer-key author/source are retained only as declared metadata. Keys and
reviewer information are never given to the answering model.

Ollama records its system prompt, response schema, temperature, thinking mode,
input-renderer version, model name, and the locally resolved checkpoint digest
when available. A missing digest is recorded as unknown; a model tag alone is
not exact checkpoint identity. Configuration changes during testing make the
report inconclusive. Other providers without configuration descriptions are
explicitly recorded as incomplete. Project check names and outcomes are
saved; replaying such checks still requires their corresponding code version.

Reports include whether answering became impossible and whether the candidate
cited the target note. An unused addition may leave answers unchanged; that
does not establish that saving it was useful. Automatic save/skip choices,
retrieval ranking, full tool-use traces, and independent multi-domain answer
validation remain later roadmap work. A synthetic poisoned-note test checks
that a misled answer is flagged and that text cannot execute storage writes;
it is not a live-model prompt-injection defense evaluation.

## Local admin writes and data retention

Legacy `POST`, `PUT`, and `DELETE /memories` are labelled local admin actions
that bypass preservation review. They remain enabled for compatibility and
seeding. To disable them, set this in the **API terminal** before starting it:

```powershell
$env:RECALLTRACE_ENABLE_ADMIN_WRITES = 'false'
```

Reviewed proposal application remains available. This setting controls a write
path; it is not user authentication. Reviewer/author names are self-declared.
Use a localhost-only, synthetic-data demo until public API access controls are
implemented.

`delete` and summary-source removal are reversible **forgetting**: historical
content, tombstones, proposal snapshots, and reports are retained for review
and rollback. Permanent erasure would need to cover all of those copies and
backups. It is not provided by these endpoints; do not promise privacy erasure
or store real customer data under that assumption.

An optional `RECALLTRACE_DATABASE_PATH` selects a separate SQLite file for a
demo or test installation. The default remains `data/recalltrace.db`. New
proposal tables are registered at startup without changing existing tables;
schema migration and backup automation remain Day 41 work.
