# 030 — Implementation plan

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

## Design

Use human-authored examples with synthetic entities. Separate a fitting split, development checks for thresholds and a reserved evaluation split. Split at the conversation or paraphrase-family level. Keep the nine reported examples as regression cases rather than an unseen benchmark. Labels represent intent and slots, not canned answers.

Generate embeddings through the configured local provider. Store derived artifacts under ignored local storage. Bind artifacts to the model, dimensions, dataset fingerprint and format. Export vendor-specific formats only for an explicitly selected training run.

## Verification and rollback

Validate distinct sample IDs, family separation, consent boundary and zero live records. Record per-split counts and a reproducible build command. Discard and rebuild a mismatched artifact.

Use synthetic fixtures first. Confirm that unauthorized and disabled cases release no additional facts or side effects. Record results in the checklist and preserve the working local snapshot.
