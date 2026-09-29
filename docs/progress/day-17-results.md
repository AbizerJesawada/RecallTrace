# Day 17 results

- Added one correction retry when the AI asks for more information but names no missing fact.
- Added checks for explicit wrong day counts and wrong cutoff-date claims in AI explanations.
- Full test suite passed.

## Live Qwen3.5:4b checks

- `lost-exception`: the retry corrected an inconsistent answer to `reject`.
- `forgotten-fact`: with the delivery-date memory, Qwen approved; without it, Qwen asked for the date instead of guessing.
- `outdated-context`: Qwen made incorrect date claims in both runs. The new checks rejected both answers, so the comparison remains inconclusive.

## Remaining gap

Passing tests and rejected bad answers do not mean Qwen is reliable yet. The explanation checks cover specific date phrases, not every possible reasoning error. No real memory was deleted or updated during these previews.