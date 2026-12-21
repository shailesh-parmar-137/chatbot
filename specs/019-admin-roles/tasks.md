# 019 — Member management disabled

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Module register](../002-chatbot-platform/modules.md)

- [ ] T001 · Define owner, operator and reviewer permissions for each action.
- [ ] T002 · Test activation with a missing source or invalid origin.
- [ ] T003 · Enforce revocation on the next action and protect the last owner.
- [ ] T004 · Verify project-filtered audit results with synthetic denied and allowed events.

## Review

Use two synthetic tenants and a revoked member. Prevent simultaneous removal of the last owner. Disable member endpoints without changing runtime grants.
