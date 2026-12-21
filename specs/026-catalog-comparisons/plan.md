# 026 — Implementation plan

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

## Design

Carry the normalized budget, comparison operator, candidate slugs and sort request separately. Reuse the catalog identity and similarity checks. Compute a maximum or minimum with Decimal over the whole matching set before truncating anything for display. Distinguish a maximum inclusive amount from a strict upper bound.

Return structured sources and citations for every option. Check values with the scoped record, deduplicate identical variants and reject contradictory evidence. Single-result and multi-option rendering must carry the same starting-price qualification.

## Verification and rollback

Use a fixture with prices below, equal to and above the cap, a missing price and a tie. Swap amounts and rerun without changing code. Disable comparisons separately from exact product lookup.

Use synthetic fixtures first. Confirm that unauthorized and disabled cases release no additional facts or side effects. Record results in the checklist and preserve the working local snapshot.
