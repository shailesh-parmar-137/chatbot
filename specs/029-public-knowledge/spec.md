# 029 — Public website coverage and freshness

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

**Scope** · M02, M03, M12, M13 · Local pilot · See [tasks](tasks.md) for actual progress.

The operator sees which public sources have usable content. Visitors get the right section, including a clear gap when a policy is empty.

**Dependencies** · 005, 006, 016, 025

**Limits** · Only existing approved staging GET paths. No live crawling or assumptions from hidden links, personal data or empty policy templates. The [master rules](../002-chatbot-platform/spec.md) apply. Use approved local data, no external inference, no business writes and no saved visitor messages.

## User scenarios and acceptance criteria

| Priority | Requirement | Scenario | Observable pass condition |
|---|---|---|---|
| P1 | FR-001 | Inspect coverage after a manual import. | SC-001 · Separate counts for products, packs, FAQ pairs and sections. |
| P1 | FR-002 | A staging policy is empty or a blog uses placeholder copy. | SC-002 · No invented policy. Only verified titles and usable text appear. |
| P1 | FR-003 | A new page fails validation or a role loses access. | SC-003 · No partial publication or stale cross-project disclosure. |
| P2 | FR-004 | A generic FAQ mentions a product family. | SC-004 · Never infer a specific product claim from general guidance. |

## Access and failure

An unknown project or revoked profile cannot use this feature. When disabled, retain the existing allowed behavior. Missing evidence cannot become a claim. Exercise both the allowed and denied paths in isolation.
