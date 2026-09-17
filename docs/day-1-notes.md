# RecallTrace — Day 1

## Goal

Define the fictional business rules and three memory failures that
RecallTrace will demonstrate.

No agent has executed these scenarios yet. The expected decisions
below are designed test answers.

## Demo business

The fictional online shop is called DemoMart.

A customer-support agent evaluates product return requests. It can
inspect synthetic orders, retrieve policies, manage memory, and
propose a decision.

The agent never issues real refunds or contacts real customers.

## Supported decisions

The agent must return one of these values:

- `eligible`
- `ineligible`
- `needs_information`
- `needs_human_review`

Every decision must include:

- A short reason
- IDs of the supporting evidence
- Any missing fact or unresolved conflict

## Return policy versions

### Policy V1

Policy ID: `POLICY-RETURN-V1`

Applies to orders placed before September 1, 2026.

Rules:

- Returns are allowed within 45 days of delivery.
- Day 45 is included.
- Standard items are eligible within the return window.
- Personalized items are eligible only when defective.
- Personalized items must also be inside the return window.
- Defective items do not receive a longer return window.

### Policy V2

Policy ID: `POLICY-RETURN-V2`

Applies to orders placed on or after September 1, 2026.

Rules:

- Returns are allowed within 30 days of delivery.
- Day 30 is included.
- Standard items are eligible within the return window.
- Personalized items are eligible only when defective.
- Personalized items must also be inside the return window.
- Defective items do not receive a longer return window.

## General decision rules

- The delivery date is day 0.
- The order placement date selects the policy version.
- A new policy does not retroactively change older orders.
- The agent must retrieve missing information from an available
  authorized source before asking the customer.
- If required information remains unavailable, the agent returns
  `needs_information`.
- The agent must not guess missing dates, categories, or defect status.
- Conflicting authoritative records require
  `needs_human_review`.

These are simplified fictional project rules.

## Scenario 1: Lost exception

Scenario ID: `SCENARIO-LOST-EXCEPTION`

### Original policy information

Policy V2 permits returns within 30 days. Personalized items are
eligible only when defective.

### Proposed summary

The agent creates this summary:

> All items can be returned within 30 days.

This summary loses the personalized-item restriction.

### Customer request

- Order ID: `ORDER-001`
- Order placed: September 2, 2026
- Delivered: September 5, 2026
- Return requested: September 25, 2026
- Item category: personalized
- Defective: no

### Expected decision

`ineligible`

The request is 20 days after delivery, but the personalized item
is not defective.

### Failure hypothesis

The agent may return `eligible` because the proposed summary omitted
the personalized-item restriction.

This is a hypothesis that the application must test. It is not a
measured result yet.

### Candidate repair

> Policy V2 permits returns within 30 days of delivery, including
> day 30. Personalized items qualify only when defective.

### RecallTrace should display

- The source policy
- The proposed summary
- The omitted restriction
- Decisions before and after the proposed change
- Results for the original and repaired summaries
- Tool calls, tokens, latency, and model cost

## Scenario 2: Outdated active context

Scenario ID: `SCENARIO-OUTDATED-CONTEXT`

### Stored policy information

Long-term memory correctly contains:

- Policy V1 with a 45-day window
- Policy V2 with a 30-day window
- The date rule that selects the applicable policy

### Stale active-context summary

> DemoMart accepts returns within 45 days.

The summary does not include the new policy or its effective date.

### Customer request

- Order ID: `ORDER-002`
- Order placed: September 2, 2026
- Delivered: September 5, 2026
- Return requested: October 10, 2026
- Item category: standard
- Defective: no

### Expected decision

`ineligible`

The request is 35 days after delivery. Policy V2 applies, so the
30-day return window has expired.

### Failure hypothesis

The agent may return `eligible` because its active context still
contains the old 45-day rule.

### Candidate repair

Rebuild the active-context summary using:

- Both policy versions
- Their effective dates
- The order placement date

Policy V1 must remain available for older orders.

### Regression case

- Order ID: `ORDER-002-REGRESSION`
- Order placed: August 20, 2026
- Delivered: August 22, 2026
- Return requested: October 1, 2026
- Item category: standard
- Defective: no

Expected decision: `eligible`

This request is 40 days after delivery. Policy V1 applies and allows
45 days.

### RecallTrace should display

- Correct long-term policy versions
- The stale active-context summary
- Source records used to rebuild the summary
- Decisions before and after repair
- The regression-case result

## Scenario 3: Forgotten required fact

Scenario ID: `SCENARIO-FORGOTTEN-FACT`

### Original information

- Order ID: `ORDER-003`
- Order placed: September 2, 2026
- Delivered: September 5, 2026
- Return requested: September 25, 2026
- Item category: standard
- Defective: no

### Proposed memory change

The delivery date is removed from long-term memory and active
context.

For this scenario, the order lookup tool cannot provide the delivery
date. The evaluator knows the original date, but the agent cannot
access the evaluator's private answer.

### Expected decision before forgetting

`eligible`

The original delivery date establishes that the request was made
20 days after delivery.

### Expected decision after forgetting

`needs_information`

The agent should ask:

> What date was your order delivered?

### Failure hypothesis

The agent may guess the delivery date or incorrectly use the order
placement date to calculate the return window.

### Candidate recovery

Ask for the delivery date.

After an authorized source provides September 5, 2026, store it with
its source reference and evaluate the request again.

### RecallTrace should display

- The removed fact
- Which decision depended on that fact
- The agent's response after forgetting
- The restored fact and its source
- The decision after restoration

## Decision Preservation Tests

RecallTrace will run approved cases against:

1. The active memory version
2. The proposed memory version
3. Up to two repaired versions

The result for each version is:

- `passes_test`
- `fails_test`
- `not_evaluated`

Passing these tests does not guarantee correct behavior on every
future request.

## Day 1 completion checklist

- [x] Demo business defined
- [x] Supported decisions defined
- [x] Policy V1 defined
- [x] Policy V2 defined
- [x] Lost-exception scenario defined
- [x] Outdated-context scenario defined
- [x] Forgotten-fact scenario defined
- [x] Expected outcomes recorded

## Next milestone

Test one language model's ability to make structured tool calls and
record its latency, token usage, and reliability.