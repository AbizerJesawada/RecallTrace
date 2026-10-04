# Day 43 results — retrieval and agent failure repair

- Removed generic question words and subject-ID echoes from retrieval relevance
  scoring. On the 11 development tasks at limit two, precision rose from
  0.438 to 0.636 while recall remained 0.778; paraphrase misses remain.
- Prevented the agent from repeating an identical empty retrieval **or**
  skipping after an empty retrieval. Both paths now reach the answerer with
  an explicit trace and can abstain. On a four-case live rerun, the agent had
  three exact-score successes, one format mismatch, and no execution failures.
- Added tests for three summary rounds preserving a protected exception,
  reviewer-feedback categories, and hundreds/thousands of synthetic notes.
  A local in-memory benchmark found the target at 100, 1,000, and 5,000 notes;
  no production latency target is claimed.

See [evaluation protocol](../evaluation-protocol.md) for the development-only
measurement, run variability, and remaining answer-scoring limitation.
