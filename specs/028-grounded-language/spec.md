# 028 — Natural answers grounded in evidence

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

**Scope** · M05, M06, M07, M09 · Local pilot · See [tasks](tasks.md) for actual progress.

The visitor gets a concise response in the requested language with an expandable source. The service must distinguish generated wording from fixed labels.

**Dependencies** · 025–027, 008

**Limits** · No raw model text, free translation of regulated content, synthetic prices or unsourced commercial promises. The [master rules](../002-chatbot-platform/spec.md) apply. Use approved local data, no external inference, no business writes and no saved visitor messages.

## User scenarios and acceptance criteria

| Priority | Requirement | Scenario | Observable pass condition |
|---|---|---|---|
| P1 | FR-001 | Ask the same question in three languages. | SC-001 · All numeric fields, units, names and source dates match across languages. |
| P1 | FR-002 | The model adds a number or rewrites a negative statement. | SC-002 · Zero unsupported claims reach the widget. |
| P1 | FR-003 | An answer lacks evidence or two sources disagree. | SC-003 · No factual generation. Ask a clarification or state the gap. |
| P2 | FR-004 | A client requests a profile introduction. | SC-004 · No fake product, invented brand detail or product citation. |

## Access and failure

An unknown project or revoked profile cannot use this feature. When disabled, retain the existing allowed behavior. Missing evidence cannot become a claim. Exercise both the allowed and denied paths in isolation.
