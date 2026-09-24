# Day 13 Results — Decision Test Foundation

## Completed

- Added decision request, evidence, and result models
- Added a local rule-based decision evaluator
- Connected real scenarios to decision requests
- Selected policies using the order placement date
- Found delivery dates in order details or saved memory
- Checked return windows and personalized-item rules
- Added a decision API endpoint
- Added unit and API tests

## API

`GET /decisions/scenarios/{scenario_id}`

Example: `outdated-context` returns `reject` because the return was
requested 35 days after delivery under a 30-day policy.

## Verification

The complete test suite passed. A request to the running API returned
the expected decision.

## Current limit

This local evaluator follows the structured scenario rules. It gives us
a dependable reference decision; it does not yet measure how an AI agent
might make a mistake after a memory change. Comparing those decisions
is the next stage.