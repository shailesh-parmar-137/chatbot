# 022 — Local embed working, packaging proposed

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Module register](../002-chatbot-platform/modules.md)

## Design

Preserve origin restrictions and the independent iframe. Version public message contracts and give each local fixture a single installation path. Plan WordPress, Blade and plain HTML hosts in [032](../032-integration-contract/spec.md). Prohibit arbitrary origin overrides and embedded secrets.

## Verification and rollback

Verify mobile and keyboard operation, a denied host, slow startup and duplicate script inclusion. Keep a previous widget release available for rollback.
