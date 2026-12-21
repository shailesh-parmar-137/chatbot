# Phase 005 tasks

- [x] T001 Define the catalog batch contract and validate the approved connector.
- [x] T002 Check pagination, active identities, public field mapping and malformed data.
- [x] T003 Track counts and sanitized failure reasons in scoped local history.
- [x] T004 Verify success and failure paths with offline responses and PostgreSQL.
- [x] T005 Document manual operation and run regression checks.

## Verification

- SC-001. The HTTP contract rejects visitor sync attempts. History reads use no source or model.
- SC-002. The two-page fixture produced five listed, one skipped and four accepted records. Only four detail requests ran.
- SC-003. Missing identity, mismatches, unknown status and malformed fields failed. Missing pack stayed empty. Internal notes were discarded.
- SC-004. Mock timeouts, certificate errors, redirects, bad responses and interrupted imports produced one sanitized CLI error. Synthetic PostgreSQL runs verified isolation and retention of the active snapshot across collection, embedding and publication failures.

The local migration was applied twice. The original 16-product snapshot stayed active. The Python suite passed 87 tests with PostgreSQL enabled. Three widget tests passed. No external source was contacted.
