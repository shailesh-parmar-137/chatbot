# Phase 006 implementation plan

Each manual import builds an ordered list of description passages. Product name
and pack accompany each passage for embedding. A passage points to an exact
character range of one normalized source record. Rank by the best matching
passage per product. Price and pack always come from that product.

Retain the original product vector for compatibility. Add project-scoped passage
vectors and an integrity record for each snapshot. Migrate old snapshots as one
passage per product without changing their timestamps, IDs or embedding model.
Publish the complete index, integrity record and active pointer in one transaction.
Verify the active content before retrieval and recheck at the end of the request.
An invalid snapshot stops search. There is no automatic rollback or source read.

Use synthetic fixtures, rollback-only integration tests and a read-only inspection
of the existing local snapshot. No external catalog requests.
