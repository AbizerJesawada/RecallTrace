# Final synthetic evaluation (Day 48)

This is a small local portfolio evaluation, **not** a claim of general agent
memory reliability. All data is synthetic. The answer keys were written before
the model run, but no independent reviewer adjudicated the labels. We did not
change prompts, weights, settings, or scoring after viewing the holdout.

## Frozen inputs and commands

| Input | SHA-256 | Size |
| --- | --- | --- |
| `data/evaluation/lifecycle_holdout.json` | `5f9f82a45d29c015e8d2dcf94ab6c98c7499155b9efa82234509f4e1c58536b8` | 12 tasks; maintenance and travel |
| `data/evaluation/laya_operations_holdout.json` | `3a42ab016821bb108d33edfc515c91fd5f0dcd756e1f23d8e084989617727938` | 36 cases; two domains × six operations × three priorities |

From the repository root, after following [local setup](setup-demo.md):

```powershell
python -m scripts.evaluate_lifecycle --dataset data/evaluation/lifecycle_holdout.json --holdout --retrieval-limit 2
python -m scripts.evaluate_lifecycle --dataset data/evaluation/lifecycle_holdout.json --holdout --live --model granite4.2:8b --retrieval-limit 2
python -m scripts.evaluate_laya_operations --dataset data/evaluation/laya_operations_holdout.json --holdout --model-dir local_models/laya-general
```

The first command uses a **key-aware deterministic fake** to test evidence
availability. It is not agent accuracy. The second runs the local Ollama model;
the third loads the optional local Laya checkpoint. Re-running a generative
model can change its results. Check dataset hashes and report failures instead
of silently substituting a different run. Neither command applies a memory
write.

## Lifecycle and retrieval

At retrieval limit two, labelled-relevant precision was **6/8 = 0.75** and
recall was **6/10 = 0.60** across 12 tasks. Four required-note instances were
missed: the two-note travel task lost both required notes, and the travel and
maintenance paraphrase tasks each lost a relevant note. The predeclared demo
target was at least **8/10**, so retrieval **missed the target**. A lexical
retriever is especially vulnerable to wording changes and multi-fact queries.

| Path | Key-aware fake | Live Granite 4.2 8B |
| --- | ---: | ---: |
| No memory | 4 correct / 12; 0 failed | 4 correct / 12; 0 failed |
| Fixed retrieval | 9 correct / 12; 0 failed | 6 correct / 12; 0 failed |
| Tool-choosing agent | 9 correct / 12; 0 failed | 7 correct / 12; 0 failed |

The live agent abstained on all four unanswerable or conflicting tasks and did
not perform an unreviewed active memory write. Its **7/12** exact-score result
missed the predeclared **8/12** demo target. The five missed tasks were the
two-note and paraphrase travel cases and the interval, two-note, and
paraphrase maintenance cases. Exact text scoring can reject a semantically
equivalent answer; we did not adjust the rubric after seeing these outputs.
The three paths share fixtures but are not interchangeable causal estimates.

The agent is bounded to three steps, four model calls, and 100 seconds per
task. These runs did not export aggregate per-path token usage, tool-call
counts, or wall latency, so **none is claimed**. Development scale, repeated
summary, expiry, source/version, and tool-choice coverage are in the
[protocol](evaluation-protocol.md) and [Day 42–45 records](progress/day-45-results.md);
their test coverage is not a live multi-session accuracy measure.

## Laya advisory signal

The frozen setup used `laya-general` with explicit review questions. Its
checkpoint emitted a warning about invalid stored temperatures, so confidence
values are not calibrated. Labels are a documented heuristic over aggregate
flags, not independent human review outcomes. The rule baseline equals those
labels by construction and is not a learned comparator.

| Expected priority | Raw high | Raw medium | Raw low |
| --- | ---: | ---: | ---: |
| High (harmful) | 0 | 12 | 0 |
| Medium (inconclusive) | 0 | 12 | 0 |
| Low (clean) | 0 | 1 | 11 |

Raw Laya missed **12/12 harmful cases** by assigning medium, had **zero**
false-high alarms on clean cases, **13/36** disagreements with the rule
baseline, and **zero** invocation failures. Each of add, update, summarize,
delete, retrieve, and filter had six cases and **two harmful misses**. Each
domain contributed 18 cases. Total local inference time was about **35.6 s**
for 36 cases on this machine; it is not a service latency guarantee.

The deterministic effective-priority floor kept all harmful cases at high
priority, regardless of Laya's output. That proves the gate is not weakened;
it **does not** show that Laya improved review. The predeclared raw-zero-miss
condition was not met. Laya therefore remains optional, untrusted advice and
must not approve writes or be advertised as a reliable classifier.

## What remains unproven

The fixtures cover only two synthetic domains and a small number of cases.
There is no independent label adjudication, confidence calibration, multi-user
security evaluation, production latency study, or broad model-variability
estimate. Feedback records have not trained a model. A second-machine run,
observed remote CI, and hands-on screen-reader check remain release gates.
See [release checklist](release-checklist.md).
