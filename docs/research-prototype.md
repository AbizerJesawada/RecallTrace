# Days 27–30 research prototype

Run from the RecallTrace root in the project virtual environment:

```powershell
python -m pytest -q
python -m scripts.run_research_demo
```

The demo uses synthetic tasks and a deterministic fake provider. It does not
load Ollama or Laya by default, save a proposal, or apply any memory change.
The output shows three review gates and a repeated before/after comparison
with an unchanged-input control.

To evaluate the *local* Laya checkpoint on the synthetic aggregate flags:

```powershell
$env:RECALLTRACE_LAYA_MODEL_DIR = (Resolve-Path "local_models/laya").Path
python -m scripts.evaluate_laya_review
python -m scripts.run_research_demo --live-laya
```

The evaluator uses nine development and nine held-out cases. It compares two
question wordings on development cases, then checks only the selected wording
on the held-out cases. An optional `--second-model-dir PATH` compares another
checkpoint if already installed. The printed confusion matrix uses rows for
expected labels and columns for Laya labels. `harmful_as_low_case_ids` is the
important miss list. Failed calls are reported separately, not relabelled as
low. The first local run matched 3/9 development labels with either question
wording and 4/9 held-out labels with the selected baseline wording. It marked
two of three high-priority held-out cases `low`. There were no failed calls.
These 18 synthetic cases do not establish deployment quality; raw Laya
priority must remain advisory. A later comparison with the general English
checkpoint selected explicit wording on development cases (4/9 correct, one
high case called low). It matched 4/9 on the same held-out cases, calling one
high case low and two medium. Because the held-out cases were already inspected
after the first run, that later result is exploratory, not fresh validation.

For a second local checkpoint, the general English Laya model is a distinct
published checkpoint. It is roughly 808 MB, so download it only if you have
enough space. This command excludes the repository's bundled subfolders:

```powershell
python -c "from huggingface_hub import snapshot_download; snapshot_download(repo_id='convaiinnovations/laya', local_dir='local_models/laya-general', ignore_patterns=['multilingual/**', 'typed-decisions/**'])"
python -m scripts.evaluate_laya_review --second-model-dir local_models/laya-general
```

Selection still uses development cases only, then checks the selected setup
on holdout once per run. The second checkpoint comparison has now been run and
is exploratory because the first holdout result was already known. The general
checkpoint is not a specialist for these review labels. See
the [official Laya model card](https://huggingface.co/convaiinnovations/laya).

To measure task-answer variation with the real local Ollama provider:

```powershell
python -m scripts.check_task_variability --model qwen3.5:4b --repetitions 3
```

This makes nine local model calls (baseline, candidate, unchanged control per
trial) on one synthetic software-version question. The script prints every
answer or error, each stream's variation flag, and a cautious conclusion. It
does not write memory. Ensure Ollama is running and that the named model is
already installed. If not, pass one that `ollama list` shows.

The labels follow a simplified rule over aggregate flags: a known introduced
wrong answer or candidate check failure is high; otherwise failed attempts,
unknown correctness, or warnings are medium; all-clean cases are low. A
candidate check failure can be inconclusive in the real suite if the baseline
also fails; the dataset deliberately omits that nuance. The actual suite gate
remains the source of the safety floor. Laya's raw priority is shown separately
and never approves a change. Its confidence is not calibrated or used as an
approval threshold.

The repeated-run control catches visible answer variation on the same input.
It does not eliminate order effects, hidden model state, or sampling error, and
it cannot establish that an answer is correct. A consistent difference is
evidence to investigate, not proof the memory change caused it.
