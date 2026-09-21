# RecallTrace — Day 7 Short-Term Working Memory

## Goal

Build temporary, session-isolated working memory for the current conversation or task.

## What We Built

- In-memory working-memory store
- Unique conversation sessions
- User, assistant, system, and tool roles
- Conversation-order preservation
- Item and character capacity limits
- Working-memory usage tracking
- Safe session clearing
- Working-memory request and response schemas
- Working-memory API endpoints
- Store and API tests

## Working-Memory Behavior

Short-term memory is stored in RAM.

It contains temporary information such as:

- User messages
- Assistant responses
- Retrieved tool results
- System instructions

It is not stored in SQLite and disappears when RecallTrace restarts.

## Session Isolation

Every conversation uses a session ID.

Information from one session cannot appear in another session. Clearing one session does not affect other sessions.

## Capacity Protection

Each session currently supports:

- Maximum 20 items
- Maximum 8,000 characters

When a limit is reached, RecallTrace rejects the new item instead of silently deleting existing context.

Day 8 will use this capacity signal to trigger filtering or summarization.

## API Endpoints

- `POST /working-memory/{session_id}/items`
- `GET /working-memory/{session_id}`
- `DELETE /working-memory/{session_id}`

## Automated Testing

Six store tests verify:

- Conversation order
- Session isolation
- Session clearing
- Item-limit protection
- Character-limit protection
- Invalid-input rejection

Five API tests verify:

- Adding and reading temporary context
- Session isolation through HTTP
- Clearing one session
- Capacity-error behavior
- Request validation

The complete project test suite passes with 31 tests.

## Manual Verification

The working-memory API was manually tested through FastAPI documentation.

Verified that:

- User, tool, and assistant items preserve their order
- Usage information is correct
- Different sessions remain isolated
- Clearing one session preserves other sessions
- Working memory disappears after an application restart

## Result

Day 7 completed successfully.

RecallTrace now has separate long-term and short-term memory systems. Automatic filtering, summarization, and AI-controlled memory operations have not been added yet.