# Phase 015 implementation plan

[Requirements](spec.md) · [Tasks](tasks.md)

## Optional module

Implement M12 as a local Python module and a synthetic command-line demonstration. A trusted configuration binds an enabled flag, tenant, project, region, timezone, allowed sources, priorities and similarity threshold. Default to disabled. No import route, real policy data, database changes, public FAQ endpoint or Winkies activation. Keep the existing catalog and its privacy checks independent.

## Retrieval and evidence

Build an immutable, in-memory snapshot for the review session. Validate public fields and filter records by approval, publication, scope, region and source before local embedding. Pin the search model version. Use approved titles and alternate phrases to identify the topic. Compare local embeddings with the same cosine metric used for the quality fixtures. Keep visitor text out of model calls. Return verified wording verbatim with the title, version, section, dates and snapshot identity.

Evaluate project-local validity at request time. Include the start and exclude expiry. Resolve all current versions of the matched topic using server-approved source priorities. A tie with differing text returns references only. Reject actions and sensitive requests before inference. Preserve the separate catalog refusal for refund requests.

## Verification

Test synthetic scope, permission, date, conflict, safety and model failures offline. Exercise the demo with local Ollama and rerun the existing private PostgreSQL, catalog and widget checks. Activation still requires project owner approval for the source, timezone and precedence.

## Server-side contract

Use `FaqIndex.build(access, records, embedder, synced_at=...)` with a trusted `Access` and validated `Version` records. The snapshot timestamp is absolute. Each version uses local wall times configured by the project. Reject ambiguous or skipped local times. A topic identifies one rule across revisions and approved sources. The combination of topic, source and version must be unique within the scoped index.

Call `index.answer(question, access, embedder)` with current permissions. A settings change invalidates this snapshot. The optional clock argument is for synthetic tests only. The real clock is rechecked after retrieval. Policy wording is returned as stored. A failed search model or a changed embedding version raises a technical error. No cloud or unconstrained answer fallback is available.

A larger source priority wins. An approved topic and version override can replace that source's priority for one revision. Compare all current records for the topic even when only one has the alternate phrase. Never use the version number or similarity score as policy precedence. Multiple equally ranked references with the same wording support one answer. Different wording produces a conflict with all winning references. An alias shared between unrelated topics yields unavailable.

This review module has its own response contract. In particular, policy conflicts carry citations. Catalog conflicts continue to omit sources. Future website integration will require approved storage, permission rechecks and a renderer for these references.
