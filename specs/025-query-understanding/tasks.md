# 025 — Work and verification

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

- [x] T001 · FR-001 · Create labeled synthetic inputs, a local inference interface and a reproducible comparison.
- [x] T002 · FR-002 · Normalize amounts and extract scoped entity candidates. Reject invalid and contradictory slots.
- [x] T003 · FR-003 · Enforce privacy and project checks before inference. Test invalid and unrelated questions.
- [x] T004 · FR-004 · Test confidence, unavailable model, disabled mode and unsupported language handling.

## Evidence required

Compare held-out intent accuracy by language, unknown inputs and false-positive rates. Report the training method and model version. Disable the new interpreter if it weakens refusal or entity accuracy.

[Local verification, limitations and repeatable checks](../002-chatbot-platform/results.md)
