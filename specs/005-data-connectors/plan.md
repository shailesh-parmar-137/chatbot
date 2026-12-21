# Phase 005 implementation plan

The local operator CLI resolves the approved profile with importer permissions.
Only the Winkies scope can select the Synnnc adapter. No browser route, scheduled
job, arbitrary URL, password or Laravel connection is involved.

1. A connector returns one validated catalog batch with page and record counts.
   Verify all list pages and identities before requesting active details. Use
   fixed HTTPS GET paths and ignore response links. Allow only public fields.
2. Validate the batch before embedding. Keep the existing atomic publication.
   Record counts alongside the final run status in the same transaction.
3. Store a fixed error category for failures. Never print response bodies, raw
   exceptions, URLs or private fields. Preserve the previous active snapshot.
   Show recent runs with a local, project-scoped history command.
4. Verify with simulated HTTP responses and synthetic PostgreSQL fixtures that
   roll back. No staging or production requests during development.
