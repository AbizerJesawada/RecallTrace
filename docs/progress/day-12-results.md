# Day 12 Results — Summary History and Rollback

## Completed

- Added permanent summary-version history
- Recorded automatic and manual summaries
- Recorded the model or summarization method
- Preserved original archived messages
- Added summary lineage between versions
- Added protected-fact tracking
- Added archived-message viewing
- Added safe summary rollback
- Prevented the same summary from being rolled back twice
- Added API endpoints for history, archived messages, and rollback
- Added unit and API tests
- Completed a real API rollback check

## API endpoints

- `GET /working-memory/{session_id}/summaries`
- `GET /working-memory/{session_id}/summaries/{version}/messages`
- `POST /working-memory/{session_id}/summaries/{version}/rollback`

## Result

RecallTrace can now inspect old summary versions, recover the original
messages behind a summary, and safely roll back an active summary
without deleting its history.