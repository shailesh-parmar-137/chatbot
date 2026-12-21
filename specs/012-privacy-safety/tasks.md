# Phase 012 tasks

- [x] T001 Check public catalog and profile text before release.
- [x] T002 Restrict model context and avoid echoing unsafe questions.
- [x] T003 Return fixed diagnostics and record a scoped blocked-content category.
- [x] T004 Verify runtime roles, RLS, transaction boundaries and scoped writes.
- [x] T005 Run synthetic, PostgreSQL, browser and localhost checks and document limits.

## Verification

- SC-001. Visitor sync routes, provider overrides and foreign projects were denied. Access was checked before and after answering.
- SC-002. Synthetic extra fields stayed out of the published records, embeddings, selector inputs and answers. A blocked public field produced only a scoped failure category and preserved the previous copy. Validation errors and widget transcript checks contained no test marker. A permission change during embedding prevented publication.
- SC-003. Detected visitor overrides and untrusted catalog instructions reached no inference call. Connector tests used local transport doubles.
- SC-004. Writes and order lookups returned neutral replies. Failures during permission lookup suppressed private diagnostics and pending results.
- SC-005. Both runtime logins passed the role and forced RLS checks. Reader writes and foreign importer inserts failed. Unfiltered synthetic vector queries under the runtime roles exposed only the current scope.
- SC-006. The same connection moved from the approved pilot scope to missing context and then a distinct synthetic tenant. Both role contexts saw zero projects between transactions after commit and rollback. The second scope existed only inside a rollback transaction.

259 Python tests, 16 widget tests and the Chrome suite passed. Eleven localhost questions, two choices and three language overrides passed against the unchanged 16-product snapshot. Migration 006 added a local reporting category. No staging or live API was called. Pattern checks cover the tested examples and require operator review for new data.
