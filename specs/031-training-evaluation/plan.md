# 031 — Implementation plan

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

## Design

Measure classification and end-to-end success separately. For each model log only counts, case IDs, durations and artifact identities. Track unsupported-claim rate, ambiguity, context reset and source accuracy. Use a development split for threshold choice, then evaluate once on reserved groups. A small sample is a pilot signal.

Compare the installed model, a lightweight supervised layer and any later fine-tuned candidate on identical examples. Require no privacy or unsupported-claim regressions, no loss on exact factual tests and an improvement on target conversations. A new chat model requires re-evaluation, a new embedder also requires a compatible index and new intent weights.

## Verification and rollback

Run offline and local-only suites and publish a test report including every failed group. Record whether any base language-model weights changed. Preserve the prior artifact and restore it if regression tests fail.

Use synthetic fixtures first. Confirm that unauthorized and disabled cases release no additional facts or side effects. Record results in the checklist and preserve the working local snapshot.
