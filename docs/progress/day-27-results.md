# Day 27 — Labelled Laya review cases

- Added 18 synthetic, aggregate-flag cases in `data/laya_review_cases.jsonl`.
  The development and held-out portions each have three high, three medium,
  and three low labels. The held-out portion is reserved for one final check.
- Added a loader that rejects malformed, duplicated, or contradictory cases.
- Added a confusion matrix and a separate count of harmful cases labelled
  `low`, plus explicit model-call failures.

The user ran `python -m scripts.evaluate_laya_review` with the local primary
checkpoint. Both question wordings matched 3/9 development labels. Each
marked all three high-priority development cases `low`, with no failed calls.
The baseline wording was selected by the predetermined tie order and checked
on holdout: 4/9 labels matched; two of three high-priority cases were marked
`low`, with no failed calls.

These labels come from a documented synthetic rule; they are not independent
human judgments or a representative task sample. This run shows a serious
harmful-miss problem for raw Laya priority on these cases, not a reliable
estimate of field performance.
