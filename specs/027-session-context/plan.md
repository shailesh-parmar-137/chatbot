# 027 — Implementation plan

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

## Design

Use a short-lived opaque handle to bounded in-process state, or authenticated context containing only server-approved references. Keep the handle in widget memory. Apply a short TTL and bounded capacity. Never infer possession of data permission from a handle. Keep the existing single-question choice token distinct.

Narrow the previous list for a comparison. Only a unique result sets focus. Resolve pronouns from focus, replace a changed flavour and clear unrelated constraints on a new topic. Re-read prices and packs every time. Return a safe clarification when a reference is missing.

## Verification and rollback

Run two interleaved threads with a fake clock. Check close, stale snapshot, profile revocation, restart, choice expiry and cross-project misuse. Roll back by ignoring new context and clearing transient handles.

Use synthetic fixtures first. Confirm that unauthorized and disabled cases release no additional facts or side effects. Record results in the checklist and preserve the working local snapshot.
