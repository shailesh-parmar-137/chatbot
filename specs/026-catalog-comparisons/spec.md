# 026 — Budget-aware search and comparisons

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

**Scope** · M04, M05, M11 · Local pilot · See [tasks](tasks.md) for actual progress.

A shopper can ask for chocolate options within a budget and compare starting prices without reading every product page.

**Dependencies** · 025, 007, 014

**Limits** · Use saved starting prices only. Stock, checkout, offers, delivery and exact per-variant quotes remain unavailable. The [master rules](../002-chatbot-platform/spec.md) apply. Use approved local data, no external inference, no business writes and no saved visitor messages.

## User scenarios and acceptance criteria

| Priority | Requirement | Scenario | Observable pass condition |
|---|---|---|---|
| P1 | FR-001 | A visitor asks for a flavour with a maximum price. | SC-001 · Every eligible result meets the cap, includes its starting price and cites its source. |
| P1 | FR-002 | A visitor asks for the cheapest item in the current set. | SC-002 · Return every equal minimum or clarify, never break a tie arbitrarily. |
| P1 | FR-003 | Price is missing, hidden or conflicting. | SC-003 · No price leaks or zero-value substitutions. No definitive recommendation based on incomplete prices. |
| P2 | FR-004 | A visitor selects one option. | SC-004 · Only a previously offered slug can resolve. The same version and price qualifiers are visible. |

## Access and failure

An unknown project or revoked profile cannot use this feature. When disabled, retain the existing allowed behavior. Missing evidence cannot become a claim. Exercise both the allowed and denied paths in isolation.
