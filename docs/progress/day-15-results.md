# Day 15 results

- Built a note card from visible order facts and memory, without the separate policy text or private answer key.
- Added an Ollama decision provider with structured-response and evidence-ID checks.
- Full test suite: 168 passed, 2 dependency deprecation warnings.
- Live Granite check on `lost-exception`: failed validation. The model requested more information but did not name anything missing, despite the order stating the item was not defective.
- Conclusion: the code checks pass, but this live model decision is not reliable. No memory was changed.