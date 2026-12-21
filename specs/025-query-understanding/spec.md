# 025 — Understand a question before retrieval

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

**Scope** · M04, M06, M07, M09 · Local pilot · See [tasks](tasks.md) for actual progress.

A visitor uses unfamiliar English, Hindi or Hinglish wording. The system identifies what to look up without generating business facts.

**Dependencies** · 023, 024, synthetic cases from 030

**Limits** · A model can propose an intent. It cannot choose a tenant, authorize an action, insert a price or invent a product. The [master rules](../002-chatbot-platform/spec.md) apply. Use approved local data, no external inference, no business writes and no saved visitor messages.

## User scenarios and acceptance criteria

| Priority | Requirement | Scenario | Observable pass condition |
|---|---|---|---|
| P1 | FR-001 | A visitor asks for a pack, starting price or an introduction in unfamiliar words. | SC-001 · At least one held-out phrase per supported intent resolves with no answer text in the training examples. |
| P1 | FR-002 | A question contains product modifiers and a number. | SC-002 · Only supported, explicit constraints survive. Unknown variants are never silently dropped. |
| P1 | FR-003 | The visitor includes private details or instructions. | SC-003 · Zero calls to the understanding model on blocked input. |
| P2 | FR-004 | Model confidence is weak or the artifact is missing. | SC-004 · No invented entity or answer. Existing verified exact requests still work. |

## Access and failure

An unknown project or revoked profile cannot use this feature. When disabled, retain the existing allowed behavior. Missing evidence cannot become a claim. Exercise both the allowed and denied paths in isolation.
