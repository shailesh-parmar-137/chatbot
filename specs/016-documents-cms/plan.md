# 016 — CMS subset active, file imports proposed

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Module register](../002-chatbot-platform/modules.md)

## Design

Keep the current fixed staging page list and active-only importer. Extract visible text, isolate FAQ pairs and bind headings to snapshots. For a future file connector require an operator-approved manifest and reject executable content. PDF page numbers, CSV stable keys and CMS slugs must remain distinguishable.

## Verification and rollback

Rehearse import failure before publication. Inspect a fixture with a removed paragraph and a private marker. Restore the last good snapshot on failure.
