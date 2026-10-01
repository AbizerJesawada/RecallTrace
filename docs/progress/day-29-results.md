# Day 29 — Model-variation control

- Added `run_task_variability_test` with 2–10 repetitions. Each trial calls the
  provider on the baseline, the previewed candidate, and the *same unchanged*
  baseline input again as a no-change control.
- A failure or a fluctuating answer makes the comparison inconclusive. A
  consistent difference is reported only if all three streams are stable and
  the control matches the baseline. It is a review signal, not causal proof or
  a correctness judgment.
- Unit tests cover a stable change, variation, failed calls, input identity,
  and the repetition bound. Added
  `python -m scripts.check_task_variability --model qwen3.5:4b --repetitions 3`
  for a local Ollama run on a synthetic software-version case. No model
  latency has been measured yet.

The user ran three real local trials with `qwen3.5:4b`. All six baseline and
no-change-control calls returned the same valid `Yes` answer. All three
candidate calls failed with `Ollama returned an inconsistent task answer.`
Consequently `candidate_varied` and `consistent_difference` are `null`, and
the conclusion is `inconclusive_failure`. This is a measured validation failure,
not evidence that the memory change caused a stable answer difference.

The user also ran three local trials with `granite4.2:8b`. All nine calls
returned valid results: baseline and no-change control answered `Yes` in every
trial, while the candidate answered `No` in every trial. All three variation
flags were `false`; `consistent_difference` was `true`. This supports a stable
answer difference for this one synthetic example. It does not prove general
causality, correctness, or robustness on other tasks.
