# 027 — Temporary follow-up context

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

**Scope** · M07, M08, M09, M14 · Local pilot · See [tasks](tasks.md) for actual progress.

A visitor narrows a list, asks for the chosen product’s weight and changes flavour without restating the budget.

**Dependencies** · 026 and 010, independent of saved history 017

**Limits** · Use volatile references. No raw transcripts, account tracking, cookies, localStorage or cross-device resume. The [master rules](../002-chatbot-platform/spec.md) apply. Use approved local data, no external inference, no business writes and no saved visitor messages.

## User scenarios and acceptance criteria

| Priority | Requirement | Scenario | Observable pass condition |
|---|---|---|---|
| P1 | FR-001 | A four-turn shopping thread changes flavour after a weight question. | SC-001 · Correct list, minimum, pack and replacement flavour. Preserve only the relevant cap. |
| P1 | FR-002 | The user closes chat, resets context or waits past expiry. | SC-002 · No prior product or budget affects the next thread. |
| P1 | FR-003 | Project, profile or snapshot changes, or a token is altered. | SC-003 · Stale reference rejected. Zero old facts in the response. |
| P2 | FR-004 | There are multiple candidate items and no unique focus. | SC-004 · Ask which item the visitor means. |

## Access and failure

An unknown project or revoked profile cannot use this feature. When disabled, retain the existing allowed behavior. Missing evidence cannot become a claim. Exercise both the allowed and denied paths in isolation.
