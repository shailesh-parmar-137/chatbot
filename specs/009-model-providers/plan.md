# Phase 009 implementation plan

[Requirements](spec.md) · [Tasks](tasks.md)

## Model selection

Keep the approved project profile and the process-local CHAT_MODEL override. Only the Ollama adapter knows the inference address. Validate the provider and role allowlist before any request. Resolve the selected tag to its full local digest and check for tag changes around inference. Keep the search version stable for the entire import or question. Never pull models or follow redirects.

## Compatibility and recovery

Store provider, role, canonical tag and digest together for new vectors. Recognize the previous EmbeddingGemma format only for the identical digest. Reject incompatible searches before retrieval. An operator can inspect both roles and explicitly rebuild from verified local products. Record a reindex separately in migration 005, keep the source timestamp, and check the base snapshot under the publication lock. A failed rebuild must leave the current snapshot active.

## Verification

Use doubles for model switches and malformed responses. Exercise reindex, races and citation stability with synthetic records in rollback transactions. Check the pilot with read-only commands and localhost smoke tests. Avoid staging requests, model downloads, profile changes and production access.
