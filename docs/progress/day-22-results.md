# Day 22 results — stale and conflict warnings

- Added warnings for notes marked stale and for same-subject notes with
  different text.
- Added an unseen-citation warning for providers that return an evidence ID
  absent from the request.
- Sent state metadata to the task-neutral model and instructed it not to
  silently choose between conflicting evidence.
- Added tests for stale, conflicting, unrelated, and unseen evidence.

Warnings do not prove which note is correct. The checker deliberately reports
"possible conflict" and leaves resolution to a reviewer.
