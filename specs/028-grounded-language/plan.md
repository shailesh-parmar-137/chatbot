# 028 — Implementation plan

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

## Design

Build an evidence packet from validated fields, passages and references. A local generator can select a discourse structure and approved excerpts. Keep names, currency, numbers, units and source labels bound to server values. Reject added facts and new links. Distinguish original English CMS wording from translated or generated text.

The widget receives only checked output. The existing deterministic renderer is a safety path and must be reported as such. A generated sentence needs independent tests before enabling it.

## Verification and rollback

Compare answer plans on changed fixtures. Reject invented fields, invalid tokens, mismatched citations, false availability, changed units and removed negation. Disable generation and keep checked rendering available.

Use synthetic fixtures first. Confirm that unauthorized and disabled cases release no additional facts or side effects. Record results in the checklist and preserve the working local snapshot.
