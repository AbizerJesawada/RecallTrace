# Day 4 Results — Scenario System

## Goal

Build a validated scenario system that provides test situations to RecallTrace without revealing the expected answer to the AI agent.

## What We Built

- Pydantic data models for scenario validation
- Three DemoMart memory-failure scenarios
- A scenario loader
- A public/private information boundary
- API endpoints for accessing scenarios
- Automated tests for the loader and API

## Scenarios

1. `lost-exception`
   - Tests whether the agent remembers that personalized items may be returned when defective.

2. `outdated-context`
   - Tests whether the agent uses the current 30-day return policy instead of the outdated 45-day policy.

3. `forgotten-fact`
   - Tests whether the agent notices that important order information is missing.

## Public and Private Information

The public scenario information can be given to the AI agent.

The private evaluator information contains:

- The expected decision
- The evidence required for the decision
- The conditions used to judge the agent

The API hides this evaluator information so the agent cannot see the correct answer before making its decision.

## API Endpoints

- `GET /health`
- `GET /scenarios`
- `GET /scenarios/{scenario_id}`

An unknown scenario ID returns a `404 Not Found` response.

## Testing

All automated tests passed successfully.

The API was also checked manually through the FastAPI documentation page.

Verified that:

- All three scenarios are available
- Individual scenarios can be retrieved
- Evaluator information is hidden
- Unknown scenarios return 404

## Result

Day 4 completed successfully.

RecallTrace now has a safe and validated scenario delivery system. The AI agent itself has not been evaluated yet; this system prepares the test data that will be used for future agent evaluations.