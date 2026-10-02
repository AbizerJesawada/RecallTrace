# Day 31 - Stored versions and operation previews

- Added the stored-memory bridge for the new `/memory-proposals` workflow.
  References supply an ID and expected active version; content and source
  metadata come from SQLite. Fabricated reference content is rejected.
- Freeze every stored dependency, including absence when adding a new ID.
  Missing, deleted, and superseded versions fail before model inference.
- Added separate preview contracts for add, update, summarize, delete,
  retrieve, and filter. Multi-note summarization consolidates the target and
  removes additional sources from candidate context.
- Retrieval and filtering operate on explicitly selected context snapshots.
  Automatic relevance ranking and agent save/skip decisions remain planned.

Database version verification does not establish external source authenticity.
Facts and answer keys remain identified as caller-supplied.

End-of-block verification: 313 tests passed. The temporary-database demo
exercised all six operations without writing to the production memory store.
See [the workflow guide](../memory-review.md).
