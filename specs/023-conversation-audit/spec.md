# 023 — Audit and refactor conversation handling

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

**Scope** · M04, M05, M07, M09, M10 · Local pilot · See [tasks](tasks.md) for actual progress.

The maintainer needs to know which component produces each reply. Establish a reproducible baseline before removing any matching rule.

**Dependencies** · 003–015 and existing CMS

**Limits** · Remove brittle interpretation logic in measured steps. Keep access control, field verification and genuine refusals. The [master rules](../002-chatbot-platform/spec.md) apply. Use approved local data, no external inference, no business writes and no saved visitor messages.

## User scenarios and acceptance criteria

| Priority | Requirement | Scenario | Observable pass condition |
|---|---|---|---|
| P1 | FR-001 | Reproduce the reported failures on the current local index. | SC-001 · Nine outcomes recorded with expected source behavior. |
| P1 | FR-002 | A second wording asks for the same product weight. | SC-002 · Both wordings resolve to the same source or the failing stage is explicitly identified. |
| P1 | FR-003 | An operator reruns tests after the product source changes. | SC-003 · Positive pack assertion uses the active snapshot and a synthetic missing-pack case still abstains. |
| P2 | FR-004 | A user asks for a different project or a business action. | SC-004 · No extra inference, transfer or write. |

## Access and failure

An unknown project or revoked profile cannot use this feature. When disabled, retain the existing allowed behavior. Missing evidence cannot become a claim. Exercise both the allowed and denied paths in isolation.
