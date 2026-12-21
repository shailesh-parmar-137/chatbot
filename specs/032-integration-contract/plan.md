# 032 — Implementation plan

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

## Design

Preserve the existing widget script and the customer preview’s on-demand iframe. Keep state inside the iframe. Validate origin, source window, message type and project before resizing. Only public project identity is client-configurable.

For a local WordPress fixture enqueue the widget once with a project attribute. For Laravel place it once in the shared Blade layout. Verify a real local installation before reporting compatibility. No hardcoded visitor-local endpoints in a hosted integration.

## Verification and rollback

Run desktop and mobile tests with allowed and denied parents, duplicate scripts, navigation, focus return and a slow answer. Verify a disabled flag removes the launcher. Roll back the widget independently of data.

Use synthetic fixtures first. Confirm that unauthorized and disabled cases release no additional facts or side effects. Record results in the checklist and preserve the working local snapshot.
