# Phase 008 implementation plan

Keep the approved profile, active snapshot and read-only index as the trust boundary.
Validate the project and the retrieved values against their source records before
using them. Check the active snapshot and profile again before returning a response.

Use deterministic text for starting prices and packs. The selector may only choose
a valid sentence index from an immutable list of source excerpts. Reject malformed
choices, injected text, unrelated records and unsupported commercial claims.
When one requested field is missing, cite the verified fields and identify the gap.
A conflict suppresses the claim.

Keep existing choice objects stable. Return citations separately with a project
display name, record slug, source timestamp, snapshot ID and verified fields.
Use plain text in the widget. Do not fetch source URLs or sync in chat.

Verify with offline fixtures, local PostgreSQL and the existing staging snapshot.
