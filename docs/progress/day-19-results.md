# Day 19 results — task-neutral AI answers

- Added a separate question/evidence/answer model that supports open-text
  answers and explicit requests for missing information.
- Added a configurable Ollama task provider whose prompt contains no shop or
  return-policy rule. It rejects malformed responses and citations to evidence
  the model was not shown.
- Kept the existing return-policy provider and routes unchanged.
- Added unit tests with a fake Ollama client for ordinary answers, missing
  information, invalid JSON, and unseen citations.

This is an adapter for caller-supplied tasks. It does not automatically learn
new domains or prove model answers correct.
