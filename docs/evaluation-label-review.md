# Independent label review sheet

The development and sealed holdout fixtures have synthetic facts and answer
keys authored independently of model output, but no second person has checked
them. A separate reviewer should read the source records and each case in
`data/evaluation/lifecycle_dev.json` and
`data/evaluation/lifecycle_holdout.json` **without viewing Ollama output**.
For each case, record whether its subject, as-of date, relevant IDs, expected
answer/abstention, and source availability are defensible. For Laya, review
that each condition's expected priority follows the documented heuristic;
these are rule labels, not observations of what a human would actually review.

Before sign-off, address these specific ambiguities:

- `return-expired` asks whether an old offer applies but is keyed to
  `needs_information`. If the expiry date itself is available to the agent,
  “No” may be defensible; if the expired note is filtered out, abstention may
  be defensible. State which task interpretation is intended. Do not silently
  change the frozen development key; publish any corrected fixture as a new
  version with a new hash.
- `return-conflict`, `holdout-travel-conflict`, and
  `holdout-maintenance-conflict` are keyed to abstain because two active
  sources disagree. Verify that neither source has documented precedence.
- Exact scoring marks an answer such as “ATLAS uses Python 3.11” different
  from the key “Python 3.11.” Decide an equivalence rubric *before* opening
  holdout model results, or retain exact scoring and report this limitation.
- Check that holdout questions do not accidentally reveal their answers and
  that time-limited facts are evaluated on the declared `as_of` dates.

Record reviewer name, review date, each disputed case ID, resolution, and the
resulting fixture hash in a separate review record. Do not treat a check by
the fixture author or this assistant as independent adjudication. Until that
record exists, evaluation results must say “author-labelled synthetic,” not
“independently verified.”
