# RecallTrace

RecallTrace is an agentic AI memory debugging project.

It tests whether updating, summarizing, filtering, or forgetting an
AI agent's memory changes important decisions. Developers can preview
a memory change, run decision tests, compare repairs, and approve or
roll back the change.

## Core question

Can an AI agent change its memory without losing the information
needed to make correct decisions?

## Demo

The first version uses a fictional customer-support agent for an
online shop.

The agent evaluates return requests using:

- Order information
- Current and historical return policies
- Long-term memory
- Short-term context
- Structured memory tools

RecallTrace demonstrates three memory failures:

1. A summary loses an important policy exception.
2. Active context continues using an outdated policy.
3. Forgetting an order fact makes a decision impossible.

## Signature feature

Decision Preservation Tests compare the agent's behavior before and
after a proposed memory change.

The system reports:

- Decisions that remain correct
- Decisions that become incorrect
- Missing information
- Regressions introduced by a repair
- Token usage
- Tool calls
- Latency
- Model cost

## Memory operations

Inspired by the AgeMem research paper, the agent can:

- Add long-term memory
- Update long-term memory
- Delete long-term memory
- Retrieve memory into active context
- Summarize active context
- Filter active context

Research paper:

https://arxiv.org/abs/2601.01885

RecallTrace adapts the memory-tool concept. The initial version does
not reproduce AgeMem's reinforcement-learning training method.

## Technology stack

### Frontend

- React
- TypeScript
- Vite

### Backend

- Python 3.11 or later
- FastAPI
- Pydantic
- SQLAlchemy

### Data storage

- SQLite

### Local AI model

- Ollama
- Granite 4.2 8B
- Local GPU inference

### Agent system

- Custom tool-calling agent loop
- Provider-independent model adapter
- AgeMem-inspired memory operations

### Testing

- pytest
- Vitest

### Development

- Git
- GitHub
- Visual Studio Code

## Current status

### Day 16 — AI decision preservation reports

- Compared AI attempts with original and proposed memory
- Kept invalid model replies separate from valid decisions
- Added an API endpoint that reports unknown results as `null`
- Added a return-rule memory to make the forgotten-delivery-date test fair
- Passed all 180 tests

Controlled tests verify the comparison and API behavior. In live checks,
Granite returned invalid replies for both `lost-exception` and
`forgotten-fact`, so those comparisons remain inconclusive. No proposed
memory change was saved.

## Reliability features

RecallTrace protects the memory system with:

- Safe responses when memory storage is unavailable
- Clear recovery actions for different failure types
- Transaction rollback to keep database sessions usable
- Separate liveness and readiness health endpoints
- Limited retry attempts for safe read operations
- No automatic retries that could duplicate memory writes
- Audit records without private memory content
- Continued API operation when the audit log is unavailable

## Development progress

- Day 1: Project planning and initial structure
- Day 2: Local Ollama model and tool-calling checks
- Day 3: FastAPI backend foundation
- Day 4: Scenario models, loader, and API
- Day 5: Versioned long-term memory storage
- Day 6: Long-term memory API
- Day 7: Short-term working memory
- Day 8: Context filtering, summarization, and compaction
- Day 9: Reliability policies, health checks, retries, and audit logging
- Day 10: Automatic rolling summaries with protected-fact preservation
- Day 11: Persistent working memory and restart recovery
- Day 12: Summary history, archived messages, and rollback
- Day 13: Decision models, scenario evaluator, and decision API
- Day 14: Before-and-after decision comparison and preservation reports
- Day 15: Memory-based Ollama decision provider and live-model validation
- Day 16: AI before-and-after reports with explicit invalid-reply handling

The recorded tool checks are feasibility results, not full agent
performance results.

## Planned duration

30 implementation days.