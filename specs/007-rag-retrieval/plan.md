# Phase 007 implementation plan

Resolve the server-approved project and verified active snapshot before retrieval.
Keep the existing model identity and per-project similarity checks. Normalize
approved aliases, Hindi numerals and common units. Permit conservative spelling
corrections only when there is one unambiguous catalog term. Require every
requested variant term and an exact pack match when a size is supplied.

Distinguish absence, clarification, inconsistent facts and service failure.
Return distinct labels for variants. A widget choice repeats the original
question with a slug and snapshot ID. Recompute eligibility on the server and
reject stale or unrelated choices. The client cannot choose a source or index.

Test using offline fixtures, rollback-only local database records and the saved
Winkies snapshot. No external API, automatic sync or model training.
