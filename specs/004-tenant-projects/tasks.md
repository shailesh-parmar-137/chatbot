# Phase 004 tasks

- [x] T001 Approve profiles with local operator commands and atomic database updates.
- [x] T002 Enforce profile, permissions, origin and revision in chat and import paths.
- [x] T003 Render branding, languages and optional suggestions from approved settings.
- [x] T004 Verify denied requests, project isolation, profile changes and revocation.
- [x] T005 Document operator workflow and run regression checks.

## Local verification

- PostgreSQL and API suite passed, including rollback of synthetic projects, invalid profile rejection, scoped answers and blocked writes.
- Widget tests passed with a simulated DOM, including removal of old choices after access denial.
- All seven local smoke cases passed against the saved staging snapshot with Ollama.
- The local panel returned the approved profile for the configured port 3001 origin. Visual browser layout remains a manual check.
