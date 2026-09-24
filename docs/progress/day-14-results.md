# Day 14 Results — Decision Preservation Tests

## Completed

- Added a preview that changes a copy of memory
- Compared decisions before and after a proposed memory change
- Recorded changed outcomes and newly missing information
- Checked both answers against the private scenario answer key
- Detected loss of the ability to decide
- Reported whether the evaluator used the changed memory
- Added the preservation-test API and tests

## Verification

- Complete test suite: 161 passing tests
- Real API test for `forgotten-fact`:
  - Before deletion: approve
  - After preview deletion: request more information
  - Lost ability to decide: true
- Real API test for `lost-exception`:
  - Answer unchanged
  - Changed memory was not used by the local evaluator

## Current limit

The local evaluator uses structured policy rules. It can detect the
effect of losing a delivery-date memory, but it cannot prove that a
misleading policy summary is safe when it did not use that summary.

A future AI decision provider can be tested with the same before-and-
after process. No proposed change was applied to real saved memory.