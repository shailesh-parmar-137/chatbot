# 020 — Commercial analytics disabled

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Module register](../002-chatbot-platform/modules.md)

- [ ] T001 · Define terminal states and deduplicate submissions.
- [ ] T002 · Check 6 answered among 10 unique submissions and an empty window.
- [ ] T003 · Test period boundaries, median latency and incomplete coverage.
- [ ] T004 · Verify zero visitor messages, foreign data and events in disabled mode.

## Review

Use ten synthetic submissions with two repeats and fixed time windows. Check median, incomplete periods and isolated tenant totals. Remove instrumentation when disabled.
