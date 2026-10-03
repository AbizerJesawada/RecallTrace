# Local retrieval and bounded memory agent (Days 39–41)

The new `/agent/retrieve` endpoint searches current active memory versions. It
requires an explicit subject and `as_of` date. The ranking is deterministic
lexical term overlap with inverse document frequency; it is **not semantic
search**. It excludes deleted versions, other or unknown subjects, expired or
not-yet-valid facts, unavailable sources, and conflicting fact keys. Shared
subject `*` must be opted into. Unknown validity and source availability are
shown as warnings. A context character limit, retrieval limit, and scan limit
prevent silent truncation. There is no derived search index to become stale:
each call queries current stored versions. A score is relevance only, not
evidence that a claim is true. Metadata is declared, not independently verified.

The `/agent/run` endpoint accepts a bounded question, subject, session ID,
date, step count, model-call count, time budget, and context budget. A local
Ollama planner can choose `retrieve`, `remember`, `propose`, `answer`, or
`skip`; the server validates every choice. The trace records actual calls,
retrieval exclusions, versions, time, and known token counts. Usage fields may
be unavailable for non-Ollama providers. No model cost is asserted. Ollama
uses a 30-second transport timeout per call. An injected provider that ignores
deadlines cannot be forcibly interrupted by this synchronous runner; do not
offer this unauthenticated endpoint as a public service.

`remember` requires a verbatim extract from an existing user message, an
explicit subject in the extract, a fact key, and caller-supplied preservation
cases. A simple conservative filter skips greetings, known secret-like text,
and duplicate content. It is not comprehensive PII detection. The message ID,
subject, and reported origin are attached to the proposed memory. The agent
cannot create expected answer keys, approve a proposal, or directly write
active memory. Other maintenance tools also create reviewed proposals only.
Unknown or missing independent keys can keep the deterministic gate
inconclusive, so a human must prepare useful cases before approval. A different
subject's note cannot be proposed by the agent. Source references are not
authentication or external verification.

Example read-only retrieval from localhost:

```powershell
$body = @{query="delivery date"; subject="ORDER-003"; as_of="2026-09-25"} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/agent/retrieve" -ContentType "application/json" -Body $body
```

The review UI has an Agent workspace for local Ollama calls. It displays the
returned tool trace and context decisions; unlike the saved proposal comparison
panel, these are actual ranked retrieval traces. The UI supplies no proposal
cases, so it can inspect answers but cannot create an approvable memory write.
Keep the app on localhost with synthetic data; subject scope is not user access
control. Poisoned memory is quoted as data to the model, but this prompt and
the narrow tool schema do not prove resistance to every prompt injection.

## Schema upgrade, backup, and retention

`memory_versions.metadata_json` records optional subject, fact key, validity
interval, source availability, reported origin, and message IDs. Existing rows
are migrated to `{}`: their subject and validity stay unknown. Schema revision
1 is applied transactionally on SQLite startup; future revisions are refused.
Before upgrading a valuable database, make an online backup into a new path:

```powershell
python -m scripts.database_lifecycle backup --database data/recalltrace.db --destination data/pre-upgrade-backup.db
python -m scripts.database_lifecycle migrate --database data/recalltrace.db
```

`restore` copies an existing backup to a **new** destination; it never
overwrites an existing database. Stop application writers before pointing the
app at a restored file. Backups and version history retain forgotten text.
The migration does not erase content or implement permanent deletion. Audit,
summary, and proposal tables retain their existing behavior; there is no new
retrieval cache requiring rebuild. Tested upgrade cases cover a legacy
`memory_versions` table, repeated migrations, backup/restore, and a future
revision refusal. The local API is unauthenticated; do not use real customer
data or expose it publicly.
