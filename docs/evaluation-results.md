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

## Day 51 update: normalized lexical retrieval

After the Day 48 record above, the scorer was replaced with a documented
normalization layer (light stemmer, a small general-English synonym lexicon,
and a generic-term guard). The ranking label is now
`lexical_idf_overlap_v2_normalized`. This is still lexical retrieval, not a
semantic model.

At retrieval limit two:

| Set | Day 48 raw overlap | Day 51 normalized |
| --- | --- | --- |
| Development (11 cases) | P 0.636, R 0.778 (7/9) | **P 0.643, R 1.000 (9/9)** |
| Old holdout (12 cases, already inspected) | P 0.750, R 0.600 (6/10) | **P 0.833, R 1.000 (10/10)** |

The old holdout was inspected during Day 48, so its Day 51 score is a
regression check, not a blind result.

A fresh sealed set, `data/evaluation/lifecycle_holdout_v2.json`
(SHA-256 `35d001dcfa3c5eaaa60b632710c92a82dbea488be24ae72ee9ae9feadc08f3d0`),
was authored after the normalizer was frozen and run once. Its **first run**
scored precision 1.000 and recall 0.900 (9/10): the miss was caused by a real
bug in which the subject ID `SHIP-55` was canonicalized through the verb
`ship` into the `deliver` synonym group and then removed as subject noise. The
ambiguous variants were dropped and a regression test added. A **post-fix**
run on the same file scored precision 1.000 and recall 1.000 (10/10), but that
file is no longer blind because it was used to find the defect. Both raw
reports are stored in
[Day 51 results](progress/day-51-results.md).

Residual precision extras on the development set are disclosed, not hidden:
`r-window` accompanies `r-delivery` on two return cases, and `s-requirement`
accompanies `s-runtime` on the three software cases. Precision is not 1.0 on
dev, and no threshold was added to force it to 1.0.

## Day 53 update: BM25, scoped keys, dependency map

The ranker is now `lexical_bm25_v3_normalized`: a standard BM25 term weight over
the same normalized term set, with per-note `content_terms` and
`fact_key_terms` match explanations. It remains lexical, not semantic. BM25 did
not change the dev or old-holdout precision/recall numbers. A real tokenizer bug
was also fixed: a possessive such as `POL-204's` had produced a bare `s` token
that matched unrelated notes, and `wrote`/`written` now unify.

Two further holdouts were authored and run once each:

| Set | Blind? | Precision | Recall | Fixed / agent correct |
| --- | --- | ---: | ---: | ---: |
| v3 first run (20) | Yes | 0.733 | 0.786 | 17/20 |
| v3 post-fix (20) | No | 0.933 | 1.000 | 20/20 |
| v4 first run (19) | Yes | 0.722 | 1.000 | 19/19 |

The v3 first run exposed the possessive and `wrote`/`written` defects. Both were
fixed generally, so the v3 post-fix score is disclosed but **not** claimed as
blind. v4 was authored after those fixes with new domains and subjects and run
exactly once; its first run is the cleanest current number. v4's precision
extras come from shared terms (`inspect` links a last-inspection note to the
interval note; the year `2026` links a "before 2026" query to recent notes).
Recall was complete, and the key-aware oracle answered all 19 cases, but a live
model might be distracted by the extras; that is unmeasured. Raw reports and
the full rationale are in the [Day 53 results](progress/day-53-results.md).

A single live `granite4.2:8b` run on v4 (58 agent model calls, 70 s agent wall
time) scored **12/19 fixed** and **11/19 agent-selected** on the unchanged
exact-match rubric, with one hard failure. Most misses were semantically correct
prose that did not equal the terse key; one was a genuine temporal miss (the
model answered the current plan when asked about the pre-2026 plan). The strict
rubric was not relaxed after viewing the outputs. Adding an explicit value-only
output contract then raised both paths to **16/19** without touching the rubric;
the remaining two errors are one format-only miss and one genuine temporal
error, plus one unstable invocation failure. The live agent improved materially
but is still **not** shown to be reliable. The frozen v4 numbers are therefore
the deterministic control, not live-model accuracy.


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

Day 51 added opt-in shared-key authentication, per-process request limiting,
request IDs, and hardening headers, plus SQLite WAL/busy-timeout/foreign-key
settings. These are a single-tenant deployment gate, **not** multi-user
identity or per-tenant isolation, and no HTTPS deployment was observed. See
[Day 51 results](progress/day-51-results.md) and the
[release checklist](release-checklist.md).
