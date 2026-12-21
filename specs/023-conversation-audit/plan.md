# 023 — Implementation plan

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

## Design

Read [the audit](../002-chatbot-platform/audit.md). Follow widget/panel.js → app/main.py → app/chat.py → app/rag → app/store.py. Classify fixed UI text, profile responses, inferred intent and cited facts separately.

Extract interpretation into its own module behind an explicit interface. Never let interpretation bypass the current profile or convert a catalog miss into a made-up fact. Keep exact and ambiguous lookups under regression tests while replacing phrase-specific behavior. Update the smoke check to verify the cited pack field when present.

## Verification and rollback

Run the local smoke test and the synthetic missing-field, provider failure and widget tests. Compare the same nine cases with the same snapshot. Revert individual refactors if evidence or scope changes.

Use synthetic fixtures first. Confirm that unauthorized and disabled cases release no additional facts or side effects. Record results in the checklist and preserve the working local snapshot.
