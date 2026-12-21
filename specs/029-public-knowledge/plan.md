# 029 — Implementation plan

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

## Design

Map each allowed slug and component to extractable fields in app/connectors/pages.py. Count skipped reasons outside the answer path. Keep title and complete answer together. Check section membership and snapshot after inference. Disable general section retrieval when public description access is removed.

Rank allowed page candidates and measure coverage for phrasing without known keywords. Keep commercial terms separate from product attributes. Page titles and question text alone cannot certify a fact.

## Verification and rollback

Verify a page removed in the next snapshot, empty policies, draft status, a private marker and an injected link with synthetic transports. A failed batch retains the prior copy. Keep unpublished pages out of citations.

Use synthetic fixtures first. Confirm that unauthorized and disabled cases release no additional facts or side effects. Record results in the checklist and preserve the working local snapshot.
