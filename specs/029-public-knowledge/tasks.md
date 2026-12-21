# 029 — Work and verification

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

- [x] T001 · FR-001 · Add per-source coverage and excluded-content reasons without raw payloads.
- [x] T002 · FR-002 · Distinguish missing, skipped and valid content. Verify source slug and heading.
- [x] T003 · FR-003 · Verify atomic publication, status, field permissions and checksums for every section.
- [x] T004 · FR-004 · Compare FAQ, product, timeline and policy queries with near-neighbour negatives.

## Evidence required

Verify a page removed in the next snapshot, empty policies, draft status, a private marker and an injected link with synthetic transports. A failed batch retains the prior copy. Keep unpublished pages out of citations.

[Local results, limitations and repeatable checks](../002-chatbot-platform/results.md#website-answers)
