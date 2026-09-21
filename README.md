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

RecallTrace will demonstrate three memory failures:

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
- Token usage, tool calls, latency, and model cost

## Memory operations

Inspired by the AgeMem research paper, the agent can:

- Add long-term memory
- Update long-term memory
- Delete long-term memory
- Retrieve memory into active context
- Summarize active context
- Filter active context

Paper:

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

### Day 7 — Short-Term Working Memory (Completed)

- Added temporary in-memory conversation storage
- Added session isolation
- Added user, assistant, system, and tool roles
- Added item and character capacity protection
- Added working-memory usage tracking
- Added working-memory API endpoints
- Added eleven store and API tests
- Verified that working memory disappears after restart
- Complete test suite: 31 passing tests

The recorded tool checks are feasibility results, not full agent
performance results.

## Planned duration

30 implementation days.