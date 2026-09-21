# RecallTrace — Day 6 Memory API

## Goal

Expose the versioned long-term memory system through a safe and validated FastAPI interface.

## What We Built

- Memory request and response schemas
- Input validation for memory operations
- Whitespace and unexpected-field protection
- Memory API router
- Create-memory endpoint
- List-current-memories endpoint
- Retrieve-current-memory endpoint
- Retrieve-memory-history endpoint
- Update-memory endpoint
- Delete-memory endpoint
- HTTP error handling
- Dedicated Memory API tests

## API Endpoints

- `POST /memories`
- `GET /memories`
- `GET /memories/{memory_id}`
- `GET /memories/{memory_id}/history`
- `PUT /memories/{memory_id}`
- `DELETE /memories/{memory_id}`

## Safety Behavior

- Active and candidate branches remain separate.
- Updates create new versions.
- Previous versions remain unchanged.
- Deletion creates a tombstone.
- Deleted memories are hidden from current-memory retrieval.
- Deleted memory history remains available.
- Duplicate creation returns `409 Conflict`.
- Invalid requests return `422 Unprocessable Entity`.
- Missing memories return `404 Not Found`.

## Automated Testing

Six dedicated Memory API tests verify:

- Creating and retrieving memory
- Listing memory by branch
- Updating and preserving history
- Tombstone deletion
- Duplicate and invalid-request handling
- Missing-memory error handling

The complete project test suite passes with 20 tests.

## Manual Verification

The Memory API was manually tested through the FastAPI documentation page.

The manual lifecycle successfully performed:

1. Create version 1
2. Retrieve the active memory
3. Update and create version 2
4. Retrieve complete history
5. Delete and create version 3
6. Confirm current retrieval returns 404
7. Confirm all historical versions remain available

## Result

Day 6 completed successfully.

RecallTrace now provides a safe API for accessing versioned long-term memory. The natural-language AI agent is not connected to this API yet; that integration will be added later.