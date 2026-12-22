# 031 — Work and verification

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

- [x] T001 · FR-001 · Establish baseline, fit local intent weights and evaluate without fitting on evaluation examples.
- [x] T002 · FR-002 · Check counterfactual factuality, citation scope, privacy and zero cross-project disclosures.
- [x] T003 · FR-003 · Define release thresholds, manual promotion and rollback. Include latency and model resource measurements.
- [ ] T004 · FR-004 · Only if justified, prepare a compatible local base model, training job and separate adapter evaluation.

## Evidence required

Run offline and local-only suites and publish a test report including every failed group. Record whether any base language-model weights changed. Preserve the prior artifact and restore it if regression tests fail.

[Local verification, limitations and repeatable checks](../002-chatbot-platform/results.md)
