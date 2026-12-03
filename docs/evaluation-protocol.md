# Development evaluation protocol (Days 42-45)

This records the **pre-Day-48 freeze**; references below to an unrun holdout
describe its status at the time of writing. The subsequent measured outcome,
including missed targets, is in [final evaluation results](evaluation-results.md).

These synthetic fixtures measure a local prototype, not production accuracy.
The memory facts and answer keys were authored before the live model runs and
are independent of those outputs, but a separate person has not adjudicated
them. No customer data or project database is used.

## Frozen development inputs and settings

| Input | SHA-256 | Purpose |
| --- | --- | --- |
| `data/evaluation/lifecycle_dev.json` | `cd40fef5ca37f3b7d5b8766d375d8ee60b7d55199b79ce18dbd0ae5e2205f86e` | Two domains, 11 tasks, relevant memory IDs and exact answer keys. |
| `data/evaluation/laya_operations_dev.json` | `db51cc449bc319ec03df29cb2ff22395b29f172f528170e254ddcb8ed6c58f0c` | Two domains, six operations, 36 synthetic review-priority cases. |
| `data/evaluation/lifecycle_holdout.json` | `5f9f82a45d29c015e8d2dcf94ab6c98c7499155b9efa82234509f4e1c58536b8` | Sealed two-domain, 12-task holdout; no model run yet. |
| `data/evaluation/laya_operations_holdout.json` | `3a42ab016821bb108d33edfc515c91fd5f0dcd756e1f23d8e084989617727938` | Sealed two-domain, six-operation, 36-case holdout; no Laya run yet. |

The retrieval development run uses `limit=2`, `context_characters=4000`,
current memory versions, subject and validity filters, and the exact query in
each case. The agent has at most three steps, four model calls, and 100 seconds.
The live model pilot used `granite4.2:8b`. The Laya operation pilot used the
locally downloaded `laya-general` checkpoint. These are development choices;
they are **not** selected using a final holdout result.

Retrieval precision is labelled-relevant selected IDs divided by selected
IDs; recall is labelled-relevant selected IDs divided by labelled relevant
IDs, micro-aggregated across cases. A missing relevant ID in the built context
is a context omission. Exact-answer scoring trims case and trailing period but
does not accept equivalent longer phrasing. `needs_information` is correct
when the case has no answer key. A provider exception, invalid response, or
exhausted agent budget is a failed run, never an incorrect or correct answer.
The key-aware fake provider tests whether labelled evidence is present; it
must not be cited as autonomous reasoning or model quality.

Laya priority is compared separately with the fixture's documented heuristic
labels. Report raw harmful-as-low misses, raw false-high alarms, disagreements
with the rule baseline, failures, and latency. The deterministic gate is
evaluated separately: it never becomes safe merely because Laya says `low`.
Laya confidence is uncalibrated and is not an approval threshold.

## Pre-declared release interpretation

The development outputs are descriptive, with counts and failures always
shown. No threshold has yet been justified for declaring retrieval, answers,
or Laya priority generally reliable. Before the Day 48 final evaluation,
use the separate held-out fixtures listed above. They have not been evaluated
by Ollama or Laya. The Day 42 runners intentionally accept development data
only. Before the Day 48 run, obtain an independent label review using the
[review sheet](evaluation-label-review.md), then lock the scoring code and
settings below. Do not tune on the holdout; if it is inspected to select a
model or threshold, call it exploratory. A meaningful general accuracy claim
also requires more than this small synthetic sample.

Pre-declared **portfolio-demo criteria**, not a claim of general model
reliability: at retrieval limit two, retrieve at least 8 of the 10 labelled
relevant-note instances in the lifecycle holdout; in the agent path, correctly
answer or abstain on at least 8 of 12 tasks, with zero invented answers on the
four unanswerable/conflict tasks and zero unreviewed active writes. Count failed
runs separately; a failure never meets a correctness criterion. Use
`granite4.2:8b`, the same prompts and budgets above, and exact-answer scoring
unless an independently reviewed equivalence rubric is frozen beforehand.
These thresholds may prove too hard; report the miss rather than changing them
after the run. For Laya, report all 36 raw predictions, harmful misses, false
high alarms, disagreements, and failures. **Do not enable Laya as a trusted
priority signal** unless raw harmful misses are zero; the deterministic safety
floor remains mandatory regardless. Laya failure does not block a portfolio
release if it is clearly marked optional and unvalidated.

## Observed development outcomes

- After the subject-token scoring fix, retrieval precision at two notes was
  0.636 (previously 0.438); recall stayed 0.778, or seven of nine labelled
  relevant-note instances. Two paraphrased queries still missed required
  notes. Key-aware fake control: no memory 4/11, fixed retrieval 9/11, scripted
  retrieval-then-answer 9/11. These fractions are **not** live answer accuracy.
- A four-case live Ollama pilot before the empty-retrieval guard found no-memory
  1/4 correct, fixed retrieval 3/4 correct, and agent 2 correct, one incorrect,
  one failed. Exact matching marked a semantically expanded answer incorrect;
  that scoring limitation was not relabelled after seeing it. A full four-case
  rerun still had an occasional planner `skip` after an empty search. A second
  general guard routes that path to the answerer for explicit abstention.
  After that fix, the full four-case live pilot had agent 3 correct, one
  exact-score mismatch, zero failed; no-memory remained 1/4 and fixed
  retrieval 3/4. This remains a tiny, potentially variable development pilot.
- Raw Laya labelled all 12 harmful operation cases below `high` (12 harmful
  misses), with 22 disagreements, zero false-high alarms, zero invocation
  failures, and about 96.3 seconds total for 36 cases. The safety floor still
  assigned urgent review to harmful cases. This does not show that Laya adds
  value; its warnings included invalid checkpoint temperatures.

- Day 51 superseded the raw-overlap scorer with a documented normalization
  layer (light stemmer, small synonym lexicon, generic-term guard). Development
  retrieval rose to P 0.643/R 1.000 and the inspected old holdout to
  P 0.833/R 1.000. A fresh sealed v2 holdout first ran at P 1.000/R 0.900,
  exposed a real synonym bug (`ship` in the `deliver` group), and scored
  P 1.000/R 1.000 after the fix; that post-fix run is not blind. See
  [Day 51 results](progress/day-51-results.md).

- Day 53 replaced the ad-hoc IDF sum with BM25 and added match explanations
  plus the Decision Dependency Map. It also authored two new holdouts. The v3
  first run (P 0.733/R 0.786, 17/20) exposed a possessive-token defect and a
  `wrote`/`written` gap; the post-fix run (P 0.933/R 1.000, 20/20) is not
  blind. The fresh v4 first run scored **P 0.722/R 1.000, 19/19 correct**.
  Both new sets are small and authored by the same person who knew the prior
  failures, so they are blind on labels but not on the class of known mistakes.
  See [Day 53 results](progress/day-53-results.md).

The reported latency depends on this machine, local model warm state, and
synthetic case sizes. No confidence interval or scalability SLO is claimed.
