# Day 23 results — multi-question preservation suite

- Added a runner that previews the same memory change across multiple task
  questions.
- Validates every case before any provider call; duplicate task IDs and
  missing target memories are rejected.
- Returns each original/proposed report plus counts of changed answers and
  failed attempts.
- Added `POST /decisions/tasks/preservation-suite` and fake-provider tests.

The suite does not save a memory change or send answer keys to the model.
