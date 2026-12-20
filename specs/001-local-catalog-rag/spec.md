# Feature specification — Local catalog assistant

Created 2026-12-20 · 001-local-catalog-rag · Local MVP

## User Scenarios & Testing

### User Story 1 — Refresh an offline catalog (P1)
As the operator I can request a read-only import from Synnnc and see how many active products were indexed. An interrupted, empty or malformed import leaves the prior snapshot usable. Test with two pages and a failed detail request.

### User Story 2 — Ask a product question (P1)
As a visitor I can ask about product names, starting prices, descriptions and pack sizes in English, Hindi or Hinglish. A response shows source and snapshot date. A partial name with several matches prompts me to choose. Unknown products and missing fields return an explicit unavailable response. Test exact names, ambiguous names, missing facts, attempted writes, unrelated questions and an offline upstream.

### User Story 3 — Embed on a local page (P2)
As an integrator I can load a script from the local service in a plain web page, open a keyboard-accessible panel and ask a question. It must work independently of the Laravel codebase and existing Next.js deployment. Test the example page, narrowed viewport, error state and a second local origin.

## Requirements
- FR-01 Allow only manual read-only staging sync. Never follow URLs supplied by the API.
- FR-02 Publish a complete snapshot of active products with explicit provenance and allowlisted fields.
- FR-03 Retrieve locally. Reject weak or unsupported questions before answer generation. Only display verified facts.
- FR-04 Keep the embedding identity with the index. Allow generation model changes independently. Unknown providers must fail closed.
- FR-05 Serve a portable widget and versioned chat API. Refuse unknown projects. No public sync endpoint.
- FR-06 No production connections, admin operations, remote models, order access, training, chat persistence or changes to existing sites.

## Success Criteria
- SC-01 Every answered fixture has the correct source and exact requested field. Zero invented prices.
- SC-02 No business API calls during chat. Zero generation calls on unsupported requests or absent evidence.
- SC-03 A broken import cannot replace a valid index. A missing index returns explicit local setup guidance.
- SC-04 A user can ask one question from a standalone page without application secrets or a framework.

## Scope decisions
One deployment serves one project. Future work includes other connectors, authenticated multi-tenant hosting, cloud adapters and production deployment. A local answer is a snapshot, never a live offer.
