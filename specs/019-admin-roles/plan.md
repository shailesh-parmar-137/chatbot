# 019 — Member management disabled

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Module register](../002-chatbot-platform/modules.md)

## Design

Model tenant membership separately from existing local database roles. Check permission on every operation. Keep onboarding in draft until scope and sources pass validation. Serialize owner changes and retain a minimal action outcome without visitor text.

## Verification and rollback

Use two synthetic tenants and a revoked member. Prevent simultaneous removal of the last owner. Disable member endpoints without changing runtime grants.
