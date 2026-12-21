# 017 — Saved conversations disabled

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Module register](../002-chatbot-platform/modules.md)

## Design

Keep permanent history distinct from [temporary session context](../027-session-context/spec.md). Future activation needs verified ownership and explicit consent. Record consent version, project, expiry and the minimum permitted references only. Resolve facts from the active index on every return.

## Verification and rollback

Use fake users and a controlled clock. Revocation must deny resume before cleanup starts. Disable saving without disrupting one-turn choices.
