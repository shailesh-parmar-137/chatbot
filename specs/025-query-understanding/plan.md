# 025 — Implementation plan

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

## Design

Return a bounded intent and confidence, with independently verified slots for entity, amount and requested fields. Feed only permitted text to local inference. Use a frozen embedder with a small supervised classifier or a schema-constrained local chat adapter. Compare the options on reserved phrases. A classifier fit and LLM fine-tuning are separate experiments.

Resolve names from the active index and recheck original variant qualifiers. Keep direct factual checks for explicit requests. A pronoun without usable context needs clarification.

## Verification and rollback

Compare held-out intent accuracy by language, unknown inputs and false-positive rates. Report the training method and model version. Disable the new interpreter if it weakens refusal or entity accuracy.

Use synthetic fixtures first. Confirm that unauthorized and disabled cases release no additional facts or side effects. Record results in the checklist and preserve the working local snapshot.
