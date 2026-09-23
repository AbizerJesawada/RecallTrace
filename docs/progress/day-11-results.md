# RecallTrace — Day 11 Persistent Working Memory

## Goal

Preserve conversations, recent messages, and rolling summaries after
the API restarts.

## Features completed

### Conversation storage

Added a `conversation_sessions` table that stores:

- Conversation ID
- Working-memory limits
- Revision number
- Creation and update times

### Message storage

Added a `conversation_messages` table that stores:

- Message ID
- Conversation ID
- Message order
- Role
- Content
- Summary status
- Archive status
- Creation time

### Persistent working-memory store

The working-memory API now uses SQLite instead of temporary RAM.

It can:

- Create conversations automatically
- Save messages permanently
- Load active messages
- Measure active-memory usage
- Keep conversations isolated
- Delete a conversation
- Restore a conversation after restart

### Persistent rolling summaries

When older messages are summarized:

- Original older messages are archived
- The summary remains active
- Recent messages remain active
- All changes are committed together
- A stale summary is rejected if the conversation changed

### Transaction safety

A message and its revision update are saved together.

If an error occurs before commit:

- The unfinished message is removed
- The revision update is cancelled
- Previously saved messages remain unchanged

### Capacity protection

Persistent working memory enforces:

- Maximum active item count
- Maximum active character count

Archived messages do not count toward active working-memory capacity.

## Tests

The tests verify:

- Table creation
- Conversation creation and lookup
- Duplicate conversation rejection
- Message ordering
- Session isolation
- Item and character limits
- Transaction rollback
- Working-memory conversion
- Restart recovery
- Persistent summary replacement
- Archive preservation
- Stale-summary conflict protection
- API restart recovery

The complete project test suite passes.

## Manual restart result

A message was added through the real API:

```text
This message must survive the restart.