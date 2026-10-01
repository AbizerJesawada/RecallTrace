# Day 26 results - local Laya smoke check

- Added `python -m scripts.check_laya_review` to exercise the real Laya adapter
  against three labelled synthetic preservation suites.
- The script reports the existing gate, expected and predicted review
  priorities, Laya's confidence, and elapsed time. It loads one local
  checkpoint once and sets Hugging Face offline for inference.
- The three labels are a small functional check. They do not establish model
  accuracy or calibrate confidence.

The user ran the real `convaiinnovations/laya-typed-decisions` checkpoint locally
on the three demo suites:

| Case | Deterministic gate | Expected priority | Laya priority | Confidence | Elapsed |
| --- | --- | --- | --- | ---: | ---: |
| New wrong answer | `harmful` | `high` | `low` | 0.509 | 50.70 s |
| Correctness unknown | `inconclusive` | `medium` | `low` | 0.516 | 0.38 s |
| No regression | `ready_for_review` | `low` | `low` | 0.595 | 0.36 s |

Laya matched 1 of 3 labels. The first elapsed time includes loading the
checkpoint. Laya warned that its `choice:11+` temperature was invalid and
clipped. This test uses three options, so that particular warning does not show
that these three confidence values were affected. The values have not been
calibrated for RecallTrace. These observations are not a performance benchmark.

The harmful report remained `harmful` despite Laya's `low` priority. Keep the
deterministic gate visible and do not use Laya's priority to schedule or approve
changes until a larger labelled evaluation and calibration support that use.
See [local Laya review](../laya-review.md).
