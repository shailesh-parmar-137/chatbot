# 024 — Implementation plan

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

## Design

Keep app/providers/ollama.py responsible for transport, model pinning and structured responses. Inject the smallest protocol into each consumer. Record semantic model identity separately from an optional intent artifact version. Search changes invalidate dependent vectors and trained intent parameters. An answer-only change should leave both usable.

Run identical fixtures through an offline double and loopback Ollama. Cloud adapter design must keep endpoints and credentials out of the widget, require explicit operator selection and have no automatic fallback.

## Verification and rollback

Compare sources, permissions, amounts and units on identical fixtures. Simulate a changed digest and transport failure. Restore the previous local model choice and check the old snapshot.

Use synthetic fixtures first. Confirm that unauthorized and disabled cases release no additional facts or side effects. Record results in the checklist and preserve the working local snapshot.
