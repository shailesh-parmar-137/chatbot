# 026 — Work and verification

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

- [x] T001 · FR-001 · Apply decimal filters to all scoped and relevant products. Test equality, strict under and empty result.
- [x] T002 · FR-002 · Implement extrema over the complete permitted candidate set with stable order and tie handling.
- [x] T003 · FR-003 · Exercise permissions, absent price, conflicting variants, real zero and unsupported currency.
- [x] T004 · FR-004 · Test choice binding, cited fields and mobile rendering of multiple priced options.

## Evidence required

Use a fixture with prices below, equal to and above the cap, a missing price and a tie. Swap amounts and rerun without changing code. Disable comparisons separately from exact product lookup.

[Local verification, limitations and repeatable checks](../002-chatbot-platform/results.md)
