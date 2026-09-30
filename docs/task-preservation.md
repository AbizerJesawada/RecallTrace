# Task-neutral memory preservation

The return-policy demo remains available. The separate task API can compare
answers for other work, such as a software-version question, without adding
return-policy instructions to the model prompt.

Send a JSON request to `POST /decisions/tasks/preservation-test`. The request
contains a question, visible facts and memories, and one proposed change to a
memory item. The service makes two independent attempts: one with the original
memory and one with a changed *copy*. It does not write the proposed change to
the database. Facts and context cannot be changed through this endpoint.

For example, this fictional project asks whether a library upgrade is possible:

```json
{
  "task_id": "library-upgrade",
  "question": "Can this project use NovaLib 5? Answer Yes or No.",
  "evidence": [
    {"evidence_id": "python-version", "content": "Python 3.11", "kind": "memory"},
    {"evidence_id": "library-rule", "content": "For this fictional example, NovaLib 5 requires Python 3.11 or later.", "kind": "fact"}
  ],
  "change": {
    "operation": "update",
    "target_evidence_id": "python-version",
    "proposed_content": "Python 3.9"
  },
  "expected_baseline": {"status": "answered", "answer": "Yes"},
  "expected_candidate": {"status": "answered", "answer": "No"}
}
```

To try it, start the API server and send this JSON as the request body in
Swagger at `http://127.0.0.1:8000/docs`. NovaLib is fictional; this example
does not make a claim about a real product or prove live-model performance.

The response includes both answers or their separate errors, whether the
answers changed, and optional exact-answer comparisons. Expected answers are
held outside the model request. `correctness_unknown: true` means the service
cannot establish correctness for both attempts; a changed answer by itself is
not a proven regression. The example's `Yes` and `No` answer keys are exact
strings, so a semantically similar model answer may not match. The Python
runner also accepts project-supplied checks; this first task API accepts answer
keys but not executable check definitions. `checks_passed` means configured
checks ran without finding an issue, not that the whole answer is correct.

Ollama must be running with the configured local model for a live API call.
The automated tests substitute a fake provider, so they do not test the live
model's quality or availability.

## Source tracing and warnings (Days 21–22)

Evidence may optionally include `subject`, `source_id`, `version`, and
`state` (`active` or `stale`). For example, a memory about the project's
Python version can use `subject: "python-version"`,
`source_id: "pyproject.toml"`, and `version: 2`. The response links cited
evidence IDs to that metadata. A replacement in the candidate is marked
`proposed: true` and does **not** retain the original source or version as if
the source had already been updated.

The report warns about evidence marked stale, multiple notes with the same
subject but different text, and citations to IDs that were not shown. These
are *possible* issues: the service does not verify that a caller-supplied
source is genuine or decide which conflicting note is true. It does not
automatically refresh stale memory.

## Multi-question suite and review gate (Days 23–24)

`POST /decisions/tasks/preservation-suite` accepts one `change` and a nonempty
list of `cases`. Each case has the same question/evidence/optional answer-key
fields as the single-task endpoint. Every case must contain the target as a
visible memory item. The suite checks all cases before calling a model, then
runs the original and proposed versions of each question independently.

The response includes all reports, a changed-answer count, failed-attempt
count, and one review status:

- `harmful`: a known-correct baseline became wrong, or a project check passed
  on the baseline and failed on the candidate.
- `inconclusive`: an attempt or check failed to run, an answer key is missing
  or mismatched, or evidence has a stale/conflict/citation warning.
- `ready_for_review`: supplied exact answer keys matched for every case and
  no warning was found. This still requires a person to review; it is **not**
  an automatic apply decision or a guarantee of truth.

For example, the same proposed Python-version change can be tested against
both "Can NovaLib 5 run?" and "Should our setup guide say Python 3.11?".
Changing one note may affect more than one answer. The suite preview never
writes the proposed change to storage, and its API does not accept executable
checks; Python callers can supply trusted project checks.
