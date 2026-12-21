# Phase 014 implementation plan

[Requirements](spec.md) · [Tasks](tasks.md)

## Catalog discovery

Use the active, verified project index and existing similarity threshold. Distinguish an explicit family list from a fact or description request in English, Hindi and Hinglish. For lists include matching variants even if one item has the exact family name. Return names, approved pack labels and citations even for one result without a description. Preserve exact identity for fact requests and the existing signed selection flow.

## Price and pack

Use only the connector's normalized minimum price and the project's currency. Preserve zero and missing values separately. Match sizes only against the pack field. Cite the pack when it identifies a price result and explain that a minimum is not a confirmed pack price. Report missing fields in the response language. Retain the original verified sentence selector for descriptions.

## Boundaries and verification

Keep stock, offers, orders, changes and unsupported dietary claims outside the answer path. Test the import boundary with a simulated transport and test variant choices against synthetic records with distinct amounts. Check the existing saved copy with local PostgreSQL, Ollama and the widget. No new sync, profile change, database migration or website integration.
