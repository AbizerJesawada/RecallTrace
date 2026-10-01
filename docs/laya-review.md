# Local Laya review (Days 25-26)

RecallTrace uses Ollama to produce written answers. The optional Laya adapter
adds a *typed, advisory priority* (`high`, `medium`, or `low`) for a person
reviewing a memory-change suite. It does not replace the deterministic
`harmful` / `inconclusive` / `ready_for_review` gate, approve a change, or
write to memory. A high model confidence is not proof that its priority is
correct. Day 26 adds a small labelled local-model smoke check.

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
python -m scripts.check_laya_review
```

The checkpoint download requires internet once and may be large. The
`local_models/` directory is ignored by Git. RecallTrace passes the explicit
local directory to Laya; it does not use a hosted Laya API or API key. If you
do not install or configure Laya, the original suite endpoint still works.
Check the official [Laya installation and model documentation](https://github.com/NandhaKishorM/laya)
for platform-specific PyTorch setup and checkpoint requirements.

The smoke check loads the real checkpoint once and asks it to prioritize three
synthetic preservation suites: a new wrong answer (`high`), unknown correctness
(`medium`), and an unchanged correct answer (`low`). It prints the existing
suite gate, expected priority, Laya's priority, confidence, and elapsed time.
The first elapsed time includes loading the checkpoint. A valid but unexpected
priority is reported as a mismatch; it does not alter the suite gate. Three
cases are too few to estimate accuracy or calibrate confidence.

In the first live run, Laya returned `low` for all three cases, matching only
the unchanged case. It returned `low` even when the deterministic gate found a
new wrong answer. The checkpoint warned about an invalid temperature for an
11-or-more-option choice, which this three-option test did not exercise.
Confidence has not been calibrated for RecallTrace. Keep the gate visible and
do not use Laya's priority to order real reviews yet. The exact observations are
in [Day 26 results](progress/day-26-results.md).

If PowerShell says the virtual environment's Python is missing, install a
supported Python and recreate `.venv` before the setup commands above. Use the
same environment for installation and the smoke check.

## API

Send the same JSON body used by
`POST /decisions/tasks/preservation-suite` to
`POST /decisions/tasks/preservation-suite/laya-review`. The response contains
the unchanged `suite` report, a separate raw `laya` attempt, and an
`effective_review_priority` safety floor. For example:

```json
{
  "suite": {"review": {"status": "inconclusive"}},
  "laya": {
    "succeeded": true,
    "signal": {"priority": "high", "answer_confidence": 0.74},
    "error": null
  },
  "effective_review_priority": "high"
}
```

This is an abbreviated shape, not a complete response. If Laya is missing or
fails, `laya.succeeded` is `false`, `signal` is `null`, and the normal suite
report remains available. Laya and the deterministic gate may disagree; Day 25
records both signals. Days 27–28 add an explicit effective priority: `harmful`
always maps to `high`, and `inconclusive` cannot map below `medium`, regardless
of Laya's raw answer. This prioritizes human review; it never grants approval.
See [research prototype](research-prototype.md) for the labelled evaluation.

The optional Python dependency is declared as `.[laya]`. The normal test suite
uses fake runners, so it does not download or load model weights.
