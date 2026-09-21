# RecallTrace — Day 8 Safe Context Compaction

## Goal

Reduce short-term context safely without losing facts, exceptions, evidence, or recent conversation information.

## What We Built

- Non-destructive context filtering
- Protected-information detection
- Recent-context preservation
- Extractive summary proposals
- Protected-information validation
- Summary safety results
- Atomic context replacement
- Stale-summary detection
- Preview and apply modes
- Context-compaction API endpoint
- Unit and API tests

## Context Filtering

The filter protects:

- System instructions
- Tool evidence
- Recent messages
- Negations and exceptions
- Policy language
- Dates, quantities, and other numbers

Less important old context can be proposed for exclusion.

Filtering does not immediately modify working memory.

## Extractive Summarization

The first summarizer uses the exact selected sentences instead of rewriting them.

This provides a safe baseline and avoids accidental meaning changes.

Each proposal records:

- Included item IDs
- Excluded item IDs
- Protected item IDs
- Missing protected item IDs
- Original context size
- Summary size

## Summary Validation

A summary is safe only when every protected item remains present.

If an exception or protected fact is missing, RecallTrace rejects the summary and preserves the original context.

## Atomic Replacement

A validated summary can replace the original conversation as one atomic operation.

The replacement either succeeds completely or changes nothing.

If a new message arrives after the summary was created, the proposal becomes stale and is rejected.

## API Endpoint

- `POST /working-memory/{session_id}/compact`

Preview mode:

```json
{
  "recent_item_count": 1,
  "apply": false
}