# Day 40 results — bounded memory-using agent

- Added a local planner loop with retrieve, remember, maintenance-proposal,
  answer and skip tools. Each step is validated, counted and returned as a
  trace; model advice cannot invoke an approval or direct write tool.
- A save candidate must be a verbatim extract from a persisted message with
  explicit subject and message lineage. Duplicate, greeting, secret-like,
  unknown subject and fabricated extraction cases fail or skip.
- Maintenance and save operations only create pending stored-memory proposals
  after caller-supplied preservation cases. The ordinary human gate and fresh
  version checks still control application.
- Tested later-session retrieval of an approved fact, wrong-subject refusal,
  poisoned tool names, budget exhaustion and rollback. Retrieval is lexical;
  the save/skip heuristic is deliberately narrow and not PII certification.
  The automated tests use fake providers; multi-domain tool-choice quality
  measurement remains open.

Live local smoke check (2026-10-03): Granite 4.2 8B used an in-memory SQLite
database with one synthetic ORDER-003 delivery note. After a warm-up call, the
agent chose `retrieve` then `answer`, returned `2026-09-05`, cited the note,
and made zero active memory writes (three model calls, about 3.4 seconds).
The first cold attempt failed at the planner's 30-second transport timeout;
this is a real startup limitation, not a successful trial. One synthetic
successful run does not establish tool-choice reliability or live performance
across domains.
