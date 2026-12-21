# 030 — Work and verification

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

- [x] T001 · FR-001 · Prepare training and evaluation files with explicit label semantics and provenance.
- [x] T002 · FR-002 · Create fictional conversation fixtures. Keep the entire family within one split.
- [x] T003 · FR-003 · Test schema, private markers, duplicate cases and missing labels.
- [x] T004 · FR-004 · Document export boundaries, model fingerprint and retraining requirements.

## Evidence required

Validate distinct sample IDs, family separation, consent boundary and zero live records. Record per-split counts and a reproducible build command. Discard and rebuild a mismatched artifact.

[Local verification, limitations and repeatable checks](../002-chatbot-platform/results.md)
