# 030 — Reusable training and evaluation examples

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

**Scope** · M07, M09, M10 · Local pilot · See [tasks](tasks.md) for actual progress.

The team can reproduce learning and measure unseen wording when changing the local model.

**Dependencies** · 023 and accepted intent vocabulary in 025

**Limits** · Use authored synthetic examples only. No customer messages, private data, scraped prices, staging records or sample answers treated as current business facts. The [master rules](../002-chatbot-platform/spec.md) apply. Use approved local data, no external inference, no business writes and no saved visitor messages.

## User scenarios and acceptance criteria

| Priority | Requirement | Scenario | Observable pass condition |
|---|---|---|---|
| P1 | FR-001 | Create a reusable set of labeled questions. | SC-001 · Every example has a label, language and partition. Zero duplicate normalized inputs across partitions. |
| P1 | FR-002 | A multi-turn example has a new budget or an ambiguous item. | SC-002 · Expected action and carried slots are explicit for each turn. |
| P1 | FR-003 | An invalid record contains contact details or an unknown label. | SC-003 · Validation fails before embedding. No raw text in errors. |
| P2 | FR-004 | Switch providers. | SC-004 · The same example IDs can be evaluated by the new adapter. |

## Access and failure

An unknown project or revoked profile cannot use this feature. When disabled, retain the existing allowed behavior. Missing evidence cannot become a claim. Exercise both the allowed and denied paths in isolation.
