# 027 — Work and verification

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

- [x] T001 · FR-001 · Keep scoped candidate IDs, focus and budget in temporary state. Resolve each turn against the active copy.
- [x] T002 · FR-002 · Clear state on close, reset and expiry. Handle cancellation and late results.
- [x] T003 · FR-003 · Bind context to project, revision, snapshot and expiry. Test two browser sessions and invalid tokens.
- [x] T004 · FR-004 · Test ambiguity, independent new questions, changed caps and explicit reset.

## Evidence required

Run two interleaved threads with a fake clock. Check close, stale snapshot, profile revocation, restart, choice expiry and cross-project misuse. Roll back by ignoring new context and clearing transient handles.

[Local verification, limitations and repeatable checks](../002-chatbot-platform/results.md)
