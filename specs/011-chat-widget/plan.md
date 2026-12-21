# Phase 011 implementation plan

[Requirements](spec.md) · [Tasks](tasks.md)

## Embedding

Add an isolated static example on the approved loopback port 3001. Load one iframe using the public project ID and the script origin. Keep the frame hidden until the panel signals readiness. Verify the source window, origin and message shape before resizing. Target the approved parent origin when sending size updates. Preserve server-side origin, project, profile and snapshot checks. Keep site styles and input focus intact.

## Interaction

Give the launcher, form, product choices, citations and close control visible keyboard focus and touch targets. Fit the open panel within the mobile viewport. Distinguish waiting, unavailable evidence, access denial and retry. Allow only one in-flight request. Clear pending actions and ignore late responses after close.

## Verification

Run offline API and DOM tests. Use headless Chrome on the existing localhost preview and a temporary static host. Compare the same price and reference, exercise keyboard and touch, check markup and simulate delayed or failed responses. Check an unapproved third origin receives no panel content. No business API, existing website changes or external hosting.
