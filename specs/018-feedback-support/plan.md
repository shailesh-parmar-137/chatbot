# 018 — Support transfer disabled

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Module register](../002-chatbot-platform/modules.md)

## Design

Associate an optional rating with a scoped answer ID. Use a replaceable value so repeated clicks cannot inflate counts. For a future support transfer render destination and selected fields first, require explicit confirmation, and deduplicate a mock transfer by request ID.

## Verification and rollback

Only use synthetic destinations. Simulate timeout, retry, cancel and disabled access. Never interpret a timeout as acknowledgement.
