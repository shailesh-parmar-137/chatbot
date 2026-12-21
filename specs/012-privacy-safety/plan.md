# Phase 012 implementation plan

[Requirements](spec.md) · [Tasks](tasks.md)

## Public data boundaries

Keep the connector's explicit field mapping. Check public text before sending a slug to the detail endpoint, before embedding and publication, and when reading a saved index. Reject complete batches containing suspected contact, credential, payment or instruction text. Record only a fixed failure category with migration 006. Preserve the active copy. Apply the same checks to public profile text. Pattern checks are conservative and cannot identify every kind of personal data.

## Chat and diagnostics

Keep chat read-only. Reject unsafe actions and sensitive questions before inference, and use verified catalog terms and source sentences for local model requests. Avoid displaying raw rejected input. Suppress request validation echoes and raw operator errors. Keep role and source selection outside model control.

## Isolation and tests

Check runtime identity and effective row policies inside each scoped database transaction. Test the actual logins, unfiltered vector retrieval, foreign writes, missing context and context reuse after both transaction endings. Use rollback-only synthetic records, offline transport doubles and the existing local preview. No live or staging calls.
