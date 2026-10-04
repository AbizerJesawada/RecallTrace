# Day 44 results — reproducible local demo package

- Added `python -m scripts.run_local_demo --database <new-file> --serve` for a
  synthetic local review workflow. It refuses to overwrite an existing file;
  the disposable seed uses fake reports, not real model output.
- Added [one-machine setup](../setup-demo.md), model troubleshooting,
  configuration, explicit migration/backup/restore instructions, and a
  source/model/data license inventory. Model weights are not bundled.
- A newly created temporary Python 3.11 virtual environment on this machine
  installed RecallTrace, passed all 361 backend tests, and seeded a new
  synthetic demo database. A second machine has **not** been verified.

The API is unauthenticated and must stay localhost-only with synthetic data.
