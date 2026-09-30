# Day 20 results — task-neutral preservation preview

- Added an in-memory preview for updating, summarizing, or deleting one visible
  memory item. The original evidence remains unchanged.
- Added independent before-and-after attempts. One failed AI attempt does not
  prevent the other from running.
- Added optional exact answer keys and project-supplied checks. If correctness
  cannot be established, the report says `correctness_unknown` instead of
  claiming the change is safe.
- Added `POST /decisions/tasks/preservation-test` and a fictional software-
  version example outside the shop domain.
- Added unit and API tests with fake providers. A live Ollama evaluation of the
  new example has not been claimed.

See [task-neutral preservation](../task-preservation.md) for the request format,
example, and limits.
