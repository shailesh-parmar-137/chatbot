# 023 — Work and verification

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

- [x] T001 · FR-001 · Trace the request from widget to API, retrieval and rendering. Record a baseline and code map.
- [x] T002 · FR-002 · Separate question interpretation from lookup. Keep the original name, field and unit guards.
- [x] T003 · FR-003 · Update the outdated local smoke expectation and retain an independent missing-pack test.
- [x] T004 · FR-004 · Run isolation, privacy, access and browser checks. Record open gaps.

## Evidence required

Run the local smoke test and the synthetic missing-field, provider failure and widget tests. Compare the same nine cases with the same snapshot. Revert individual refactors if evidence or scope changes.

[Local verification, limitations and repeatable checks](../002-chatbot-platform/results.md)
