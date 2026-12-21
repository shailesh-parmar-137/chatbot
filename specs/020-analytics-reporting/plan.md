# 020 — Commercial analytics disabled

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Module register](../002-chatbot-platform/modules.md)

## Design

If enabled, assign a project-scoped submission ID. Store terminal outcome and elapsed time buckets only. Count one terminal state per submission. Separate answered share, feedback and independently measured correctness. Empty windows display missing data.

## Verification and rollback

Use ten synthetic submissions with two repeats and fixed time windows. Check median, incomplete periods and isolated tenant totals. Remove instrumentation when disabled.
