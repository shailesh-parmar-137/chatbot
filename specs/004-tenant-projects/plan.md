# Phase 004 implementation plan

Keep one trusted deployment scope, Winkies. Store its approved profile and monotonic
revision on the existing PostgreSQL project row. Use the private cluster owner CLI
for validated changes. Reuse reader and importer memberships and row security.
The TOML file is a draft. Only bootstrap a missing profile during migration.

Check the approved service and embedding origins, tenant and project before serving
content. Render escaped profile values, restrict frame ancestors and reject stale
widget revisions. Recheck access before returning a chat answer. Keep public
administration, other real tenants, production and automatic sync out of scope.

Verify via offline API and widget tests, transaction-scoped PostgreSQL fixtures,
and local smoke tests against the existing snapshot. No business API calls.
