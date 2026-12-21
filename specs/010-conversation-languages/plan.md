# Phase 010 implementation plan

[Requirements](spec.md) · [Tasks](tasks.md)

## Language

Use the project language list for the panel and the API. Honor explicit choices first. Improve Roman Hindi detection for common price, weight and information words. Return the resolved language with each reply. Localize the panel controls and transient messages while retaining original names, excerpts, units, amounts and source references.

## One pending question

Keep the original question and language in the open panel. Use a process-local signature for each offered slug, bound to the approved scope, profile revision, snapshot, question and language. Reject changed choices before inference. Recheck the active snapshot and recompute eligibility as before. The signature requires no transcript storage. A server restart requires asking again.

Only the latest response may offer actions. Invalidate callbacks on selection, replacement, language change or cancellation. On close, abort any request, clear the draft and transcript, and ignore late responses. A stale selection offers a fresh question without the old choice.

## Verification

Use offline language fixtures, API and widget tests, rollback-only database tests and localhost checks against the existing catalog. No model installation, business API requests or persistent conversation history.
