# 031 — Evaluate models and decide on fine-tuning

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

**Scope** · M06, M09, M10 · Local pilot · See [tasks](tasks.md) for actual progress.

The operator can compare an unmodified baseline with a learned component and decide whether more training is justified.

**Dependencies** · 024, 025, 030

**Limits** · No cloud training, implicit model downloads, production switch or reuse of private chat logs. A fitted classifier changes its own parameters only. The [master rules](../002-chatbot-platform/spec.md) apply. Use approved local data, no external inference, no business writes and no saved visitor messages.

## User scenarios and acceptance criteria

| Priority | Requirement | Scenario | Observable pass condition |
|---|---|---|---|
| P1 | FR-001 | Run the same held-out cases before and after training. | SC-001 · Report per-intent counts and accuracy with failures, data split and version. |
| P1 | FR-002 | Prices change in a fixture after fitting. | SC-002 · Updated facts appear without retraining. |
| P1 | FR-003 | A model candidate regresses on safety or accuracy. | SC-003 · It stays inactive and prior artifacts remain recoverable. |
| P2 | FR-004 | Errors persist after improving retrieval and prompts. | SC-004 · Document a measured go or no-go decision for an LLM adapter. |

## Access and failure

An unknown project or revoked profile cannot use this feature. When disabled, retain the existing allowed behavior. Missing evidence cannot become a claim. Exercise both the allowed and denied paths in isolation.
