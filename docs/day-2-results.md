# RecallTrace — Day 2 Model Feasibility

## Goal

Check whether a local language model can produce structured calls
for the six RecallTrace memory operations.

## Environment

- Operating system: Windows
- Python: 3.11.9
- Node.js: 24.15.0
- npm: 11.12.1
- GPU: NVIDIA GeForce RTX 5050 Laptop GPU
- GPU memory: 8151 MiB
- Ollama: 0.34.1
- Ollama Python client: 0.6.2
- Model: granite4.2:8b
- Model processor: 100% GPU
- Test context size: 4096 tokens
- Temperature: 0

## Single retrieval test

The model was instructed to call `retrieve_memory` with an exact
query and result limit.

Results:

- Tool selected: retrieve_memory
- Arguments correct: yes
- Elapsed time: 8.22 seconds
- Prompt tokens: 370
- Generated tokens: 136
- Result: pass

## Six-operation test

| Operation | Time | Result |
|---|---:|---|
| add_memory | 9.72 seconds | Pass |
| update_memory | 5.40 seconds | Pass |
| delete_memory | 2.89 seconds | Pass |
| retrieve_memory | 2.55 seconds | Pass |
| summarize_context | 5.19 seconds | Pass |
| filter_context | 6.74 seconds | Pass |

Summary:

- Passed: 6/6
- Total time: 32.48 seconds
- Failed structured calls: 0

## Interpretation

Granite 4.2 8B can produce a valid example call for every planned
RecallTrace memory operation on this computer.

This is a feasibility check, not a reliability benchmark. Each
instruction clearly identified the required operation, and each case
was executed only once.

The test does not yet show whether the model can:

- Select the correct tool from an ambiguous real request
- Use a sequence of multiple tools
- Handle actual tool results
- Make correct return-policy decisions
- Behave consistently across repeated runs

## Initial development settings

- Run the model locally through Ollama.
- Use granite4.2:8b as the initial development model.
- Use a 4096-token context during early development.
- Use temperature 0 for repeatable evaluation.
- Compare no more than three repair candidates.
- Record tool calls, token counts, latency, and failures.

## Day 2 conclusion

The local model and hardware are feasible for beginning the
RecallTrace implementation.

Next: scaffold the FastAPI backend and create the first health
endpoint.