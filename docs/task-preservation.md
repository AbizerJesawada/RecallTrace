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
