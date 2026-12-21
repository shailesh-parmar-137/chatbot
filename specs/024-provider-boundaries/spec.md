# 024 — Independent inference capabilities

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

**Scope** · M06, M04, M05, M09 · Local pilot · See [tasks](tasks.md) for actual progress.

An operator can change the local answer model without rebuilding compatible search vectors. A provider should be replaceable independently of the widget.

**Dependencies** · 009, 023

**Limits** · Ollama remains the sole network destination on loopback. Future API vendors require a separate deployment decision. The [master rules](../002-chatbot-platform/spec.md) apply. Use approved local data, no external inference, no business writes and no saved visitor messages.

## User scenarios and acceptance criteria

| Priority | Requirement | Scenario | Observable pass condition |
|---|---|---|---|
| P1 | FR-001 | Change the answer implementation while keeping the embedder fixed. | SC-001 · Same evidence and embedding identity, zero reimports. |
| P1 | FR-002 | Choose an incompatible embedder or intent artifact. | SC-002 · No response is computed with mismatched vectors. |
| P1 | FR-003 | A client supplies a provider, secret or arbitrary host. | SC-003 · Request rejected before provider use. |
| P2 | FR-004 | A candidate adapter fails or emits invalid data. | SC-004 · No external retry or unsupported answer. |

## Access and failure

An unknown project or revoked profile cannot use this feature. When disabled, retain the existing allowed behavior. Missing evidence cannot become a claim. Exercise both the allowed and denied paths in isolation.
