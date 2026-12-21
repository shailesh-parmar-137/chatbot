# 018 — Support transfer disabled

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Module register](../002-chatbot-platform/modules.md)

- [ ] T001 · Test one effective rating per answer after edits.
- [ ] T002 · Create a mock destination registry scoped by project.
- [ ] T003 · Preview selected fields and omit hidden messages and credentials.
- [ ] T004 · Exercise timeout and duplicate acknowledgement with zero external sends.

## Review

Only use synthetic destinations. Simulate timeout, retry, cancel and disabled access. Never interpret a timeout as acknowledgement.
