# Hands-on screen-reader acceptance checklist

The automated Playwright keyboard and axe scans are **not** a screen-reader
test. This checklist is for a person using Narrator or NVDA in a real desktop
browser. Record the browser, reader/version, date, pass/fail, and the words
announced. Do not mark Day 38 complete from a DOM snapshot alone.

1. Start the local synthetic demo from [setup](setup-demo.md). On Windows,
   Narrator can be started by the person at the keyboard with
   `Windows + Ctrl + Enter`. If a privacy or installation prompt appears,
   the person must handle it; the agent must not bypass it.
2. Open the UI. Press `Tab` once. Check that the skip link is announced and
   moves focus to the main content when activated.
3. Navigate by headings and landmarks. Check the review queue, memory
   explorer, proposal detail, and agent workspace have meaningful names and
   order. The same information should not require understanding a screenshot.
4. Open a synthetic harmful proposal. Confirm its harmful gate, reasons, and
   disabled/non-approval state are announced. Repeat for inconclusive and
   clean proposals.
5. On a clean proposal, move through the feedback category, reason, and
   confirmation controls by keyboard. Check labels, required state, focus,
   error feedback, approval success announcement, and rollback feedback.
6. Trigger a recoverable error and confirm the message is announced, focus is
   usable, and a retry does not create duplicate approval.
7. At narrow/mobile browser width, repeat keyboard navigation and check that
   no control is unreachable or hidden off-screen.

Do not use real customer data. Record any failure with the exact control and
spoken output, then fix and re-test. In the current automation environment the
Windows accessibility bridge exposes no active desktop, so this manual pass
has **not yet been observed**.
