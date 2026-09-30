# Day 21 results — evidence provenance

- Added optional subject, source ID, version, and state metadata to task
  evidence without breaking older requests.
- Linked model-cited evidence IDs to the supplied source metadata in the
  before-and-after report.
- Marked replacement text as proposed and removed the old source/version from
  the candidate copy so a proposal is not misrepresented as source-backed.
- Added unit and API tests using fake providers.

Source metadata is caller-supplied; RecallTrace does not authenticate it.
