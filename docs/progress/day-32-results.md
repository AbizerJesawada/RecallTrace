# Day 32 - Frozen proposals, reports, and no-change controls

- Added proposal and decision-audit tables. A saved proposal reopens its exact
  request, memory snapshots, before/after task inputs, reports, and hashes.
- Run baseline, candidate, and unchanged-input control attempts separately.
  Control variation and failed attempts block application.
- Record declared answer-key author/source without sending keys to the model.
  Store actual provider prompt/settings and resolve the Ollama checkpoint
  digest when available; otherwise label checkpoint identity unknown.
- Added cases for all operations, lost summary exceptions, irrelevant
  additions, stale retrieval, and poisoned notes. Reports separately expose
  loss of answering ability and whether the candidate cited the target note.
- Trusted project checks can flag an unsupported claim even with a valid
  citation. Generic source labels and matching caller keys are not proof of
  truth; broader independent validation remains Day 42 work.

End-of-block verification: 313 tests passed. Poisoned-note tests use synthetic
providers; no new live-model robustness measurement is claimed.
