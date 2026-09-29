# Project-supplied decision checks

RecallTrace can compare an agent's answer before and after a proposed memory
change without assuming the task is about shop returns. A project may supply
checks for facts or rules it can independently verify.

Each check implements `check(request, result)` and returns:

- a tuple of issues if it could run (an empty tuple means it found no issue);
- `None` if it cannot apply to this answer or lacks the required evidence.

`run_decision_checks` reports `unknown` when no check applies, `failed` when
one or more issues are found, and `checks_passed` when at least one check ran
and found no issue. **`checks_passed` is not a claim of full correctness.**
If a check crashes, the runner reports `failed` without exposing the check's
exception text.

The fictional return demo uses `ReturnDateCheck` to audit specific date
phrases against visible order evidence. It does not run on an unrelated
project task. A project can pass its own checks to `OllamaDecisionProvider`
through the `checks` argument; omitting that argument retains the return-date
demo check. It does not extract dates embedded in free-text memory. The
model's answer is still subject to evidence-ID validation.

The existing Ollama prompt and outcome enum remain suited to yes/no return
questions. Supporting open-ended tasks requires additional provider and
evaluation adapters; this checker interface is a foundation, not that full
generalization.
