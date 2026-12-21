# 024 — Work and verification

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

- [x] T001 · FR-001 · Specify independent embedding, understanding and constrained answer interfaces in app/provider.py.
- [ ] T002 · FR-002 · Check model identity and dimensions on load and during use. Return reindex or retrain guidance.
- [x] T003 · FR-003 · Keep provider selection server-side. Cover unknown models and off-host redirects.
- [ ] T004 · FR-004 · Exercise two offline implementations, unavailable service, and rollback to the prior model.

## Evidence required

Compare sources, permissions, amounts and units on identical fixtures. Simulate a changed digest and transport failure. Restore the previous local model choice and check the old snapshot.

[Local verification, limitations and repeatable checks](../002-chatbot-platform/results.md)
