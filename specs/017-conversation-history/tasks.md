# 017 — Saved conversations disabled

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Module register](../002-chatbot-platform/modules.md)

- [ ] T001 · Specify opt-in, decline, owner switch and retention policy.
- [ ] T002 · Enforce consent and tenant scope at save, list and resume.
- [ ] T003 · Implement expiry, deletion and revocation before allowing persistence.
- [ ] T004 · Test anonymous close, disabled mode, two users, stale prices and account changes.

## Review

Use fake users and a controlled clock. Revocation must deny resume before cleanup starts. Disable saving without disrupting one-turn choices.
