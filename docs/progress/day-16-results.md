# Day 16 results

- Added before-and-after AI decision attempts for proposed memory changes.
- Kept invalid Ollama replies separate from valid decisions.
- Added an assessment that uses `null` when an answer cannot be judged.
- Added the `/ai-preservation-test` API endpoint.
- Controlled API tests: 8 passed.
- Added an unchanged return-rule memory to `forgotten-fact`, so only its delivery-date memory disappears during the test.
- Live Granite checks for `lost-exception` and `forgotten-fact`: both attempts in each scenario failed validation because the model requested more information without naming what was missing.
- Therefore, the live comparisons are inconclusive. They do not show that either memory change is safe or harmful.
- No proposed memory change was saved.
- Full test suite: 180 passed.