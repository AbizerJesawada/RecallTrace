# Local Laya review (Day 25)

RecallTrace uses Ollama to produce written answers. The optional Laya adapter
adds a *typed, advisory priority* (`high`, `medium`, or `low`) for a person
reviewing a memory-change suite. It does not replace the deterministic
`harmful` / `inconclusive` / `ready_for_review` gate, approve a change, or
write to memory. A high model confidence is not proof that its priority is
correct. Day 26 will compare Laya signals against labelled test cases.

The adapter sends Laya only aggregate numbers: case count, changed-answer
count, failed-attempt count, introduced-wrong-answer count, candidate-check
failure count, unknown-correctness count, and warning kinds. It does not send
raw questions, memory text, answer reasons, or task IDs. The model stays on
your machine after its checkpoint is downloaded.

## Optional setup on Windows PowerShell

From the RecallTrace directory with the project virtual environment active:

```powershell
python -m pip install -e ".[laya]"
python -c "from huggingface_hub import snapshot_download; snapshot_download(repo_id='convaiinnovations/laya-typed-decisions', local_dir='local_models/laya')"
$env:RECALLTRACE_LAYA_MODEL_DIR = (Resolve-Path "local_models/laya").Path
```

The checkpoint download requires internet once and may be large. The
`local_models/` directory is ignored by Git. RecallTrace passes the explicit
local directory to Laya; it does not use a hosted Laya API or API key. If you
do not install or configure Laya, the original suite endpoint still works.
Check the official [Laya installation and model documentation](https://github.com/NandhaKishorM/laya)
for platform-specific PyTorch setup and checkpoint requirements.

## API

Send the same JSON body used by
`POST /decisions/tasks/preservation-suite` to
`POST /decisions/tasks/preservation-suite/laya-review`. The response contains
the unchanged `suite` report and a separate `laya` attempt. For example:

```json
{
  "suite": {"review": {"status": "inconclusive"}},
  "laya": {
    "succeeded": true,
    "signal": {"priority": "high", "answer_confidence": 0.74},
    "error": null
  }
}
```

This is an abbreviated shape, not a complete response. If Laya is missing or
fails, `laya.succeeded` is `false`, `signal` is `null`, and the normal suite
report remains available. Laya and the deterministic gate may disagree; Day 25
only records both signals. It does not silently choose one.

The optional Python dependency is declared as `.[laya]`. The normal test suite
uses fake runners, so it does not download or load model weights.
