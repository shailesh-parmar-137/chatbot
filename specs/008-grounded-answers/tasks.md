# Phase 008 tasks

- [x] T001 Preserve the requested fields and handle partial answers in all three languages.
- [x] T002 Validate product, project, snapshot and exact excerpt provenance.
- [x] T003 Reject invalid model output and unsupported claims.
- [x] T004 Display dated citations without changing the product choice contract.
- [x] T005 Test failure paths and trace answered requests to the saved snapshot.

## Verification

- SC-001. Five synthetic answers traced to one project, product slug, version, source timestamp and the exact fields displayed.
- SC-002. Starting price, 50 g and the complete sentence containing “no added sugar” were preserved. Missing pack text was checked in English, Hindi and Hinglish.
- SC-003. Weak, missing and conflicting evidence made no selector calls and produced no citations. Foreign and stale references failed validation.
- SC-004. Invalid indexes, duplicate JSON keys, extra text, unrelated records and invented prices were rejected. A valid index selected the original sentence.

The full suite passed 168 Python tests and three simulated widget tests. Eleven local HTTP questions and two follow-up choices passed against the existing 16-product snapshot. The widget was tested with DOM doubles. No live or staging API was contacted.
