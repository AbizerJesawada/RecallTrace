# Day 46 results — isolated synthetic showcase

- Chose a prerecorded static showcase because the interactive API lacks
  authentication, per-user isolation, request limits, and public HTTPS setup.
- Added a three-case before/after display and lifecycle explanations using
  synthetic fixture data only. The page labels itself recorded, makes no API
  calls, and performs no memory writes.
- Added an isolated Vite build (`npm run build:showcase`) whose output includes
  only the showcase entrypoint and assets. It was packaged locally, not
  published; this checkout has no GitHub remote.

See [showcase instructions](../showcase.md). A real-data/public API policy is
out of scope and remains a release boundary.
