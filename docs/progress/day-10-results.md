# RecallTrace — Day 10 Automatic Rolling Summaries

## Goal

Automatically reduce long conversations without losing recent
messages or important decision information.

## Features completed

### 1. Automatic summary alarms

RecallTrace checks two working-memory limits:

- Message count
- Total character count

Automatic summarization begins when either limit reaches 75%.

### 2. Recent-message preservation

The latest six messages remain unchanged.

Only older conversation messages become summary candidates.

### 3. Atomic rolling-summary replacement

Older messages are replaced with one summary while recent messages
remain in their original form.

If a new message arrives while a summary is being generated,
RecallTrace rejects the outdated summary and keeps the complete
conversation.

### 4. Local Granite summarization

RecallTrace uses the local `granite4.2:8b` model through Ollama.

Granite generates a concise summary without requiring a paid API.

Reasoning mode is disabled so Granite returns summary text directly.

### 5. Protected-information guard

RecallTrace recognizes important information such as:

- Policies and exceptions
- Numbers and deadlines
- Damage or defects
- Evidence and photographs
- Refunds and replacements
- Approval and confirmation details
- Time periods

Protected information is preserved exactly.

### 6. Separate safe and summarizable information

Granite summarizes only non-protected older conversation.

RecallTrace adds protected facts separately, preventing duplicate
or missing critical information.

### 7. Safe rejection

A generated summary is rejected when:

- It is empty
- It exceeds the size limit
- It is not smaller than the original context
- The conversation changes during generation
- Working-memory capacity would be exceeded
- Ollama is unavailable

The original messages remain unchanged after rejection.

### 8. Automatic API integration

After a message is added to working memory, the API checks whether
rolling summarization is required.

If summarization fails, the new message remains stored.

## Real-model result

The final Granite smoke test produced:

- Messages before: 15
- Messages after: 7
- Older messages summarized: 9
- Recent messages preserved: 6
- Characters before: 794
- Characters after: 751
- Generation time: 1.29 seconds
- Result: PASS

The generated result preserved all protected policy facts.

## Tests

The complete project test suite contains:

```text
96 passed