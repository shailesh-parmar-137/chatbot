# 003 — Modular monolith implementation plan

## Scope
One local FastAPI process, one separate manual import command and one approved Winkies deployment profile. Existing HTTP routes, CLI commands, project identifiers, pgvector records and widget payloads must keep working. Future commercial modules stay off.

## Boundaries
- Resolve a validated server profile before opening a session. Carry the tenant/project pair explicitly through imports and reads. Require both project membership and enabled status in PostgreSQL.
- Keep source URLs inside reviewed connectors. Only the CLI resolves a connector. Validate normalized product fields before embedding or publishing.
- Select local model adapters from a closed registry. Require the same search model identity during import and retrieval. Exact numeric facts come from the selected evidence.
- Separate question matching, vector ranking and cited answer formatting. Check the active snapshot again before delivery.
- The optional connector can be absent for read-only deployments. Unknown model or connector names must never trigger arbitrary code or remote requests.

## Verification
Use synthetic tests to switch project vocabulary, connectors and models. Exercise missing scope, changed snapshots, disabled imports, missing evidence and invalid model output. Run the private database tests with rollback, then use the existing local snapshot for the seven HTTP smoke cases. Do not refresh staging or change production data.
