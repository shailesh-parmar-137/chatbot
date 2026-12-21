# Chatbot modules

[Master specification](spec.md) · [003 — Core architecture](../003-core-architecture/spec.md) · [Feature format](feature-template.md)

**Core** ka matlab shared requirement hai. **Pilot** pehle project ka use case hai. **Future** possible features hain, current release ka commitment nahi. Ye list implementation status nahi dikhati.

| ID | Module | Responsibility / features | Scope | Separate spec |
|---|---|---|---|---|
| M01 | Tenant aur project | Project identity, site permissions, branding, enabled features, data isolation | Core | [004 — Spec](../004-tenant-projects/spec.md) |
| M02 | Data connectors | Approved read-only sources, normalized fields, manual import | Core | [005 — Spec](../005-data-connectors/spec.md) |
| M03 | Knowledge base | Cleanup, duplicate checks, source metadata, snapshot version, refresh failure recovery | Core | [006 — Spec](../006-knowledge-base/spec.md) |
| M04 | Search aur retrieval | Index, embeddings, relevant passages, exact entity match, confidence aur ambiguity | Core | [007 — Spec](../007-rag-retrieval/spec.md) |
| M05 | Answer aur evidence | Verified facts, citations, clarification, conflict handling, unavailable response | Core | [008 — Spec](../008-grounded-answers/spec.md) |
| M06 | Model providers | Search aur answer models ki independent choice, compatibility aur local-only policy | Core | [009 — Spec](../009-model-providers/spec.md) |
| M07 | Conversation aur languages | Supported language, single-question clarification, accessible errors | Core | [010 — Spec](../010-conversation-languages/spec.md) |
| M08 | Widget aur integrations | Website embedding, brand appearance, mobile, keyboard, permitted origins | Core | [011 — Spec](../011-chat-widget/spec.md) |
| M09 | Privacy aur safety | Sensitive fields exclude karna, tenant boundary, unsafe requests aur prompt injection handle karna | Core | [012 — Spec](../012-privacy-safety/spec.md) |
| M10 | Quality aur operations | Sync status, model availability, evaluation questions, regression checks | Core | [013 — Spec](../013-quality-operations/spec.md) |
| M11 | Product catalog | Product discovery, variant selection, starting price, pack aur description | [Pilot](projects/winkies.md) | [014 — Spec](../014-product-catalog/spec.md) |
| M12 | FAQ aur policies | Approved FAQ, policy versions, effective dates aur conflict resolution | Future | [015 — Spec](../015-faq-policies/spec.md) |
| M13 | Documents aur CMS | Approved PDF, CSV, website content aur CMS connectors, page-level sources | Future | [016 — Spec](../016-documents-cms/spec.md) |
| M14 | Conversation history | Multi-turn context, retention, consent aur deletion rules | Future | [017 — Spec](../017-conversation-history/spec.md) |
| M15 | Feedback aur support | Helpful rating, unanswered questions aur approved human handoff | Future | [018 — Spec](../018-feedback-support/spec.md) |
| M16 | Admin aur roles | Project onboarding, membership, operator permissions aur audit history | Future | [019 — Spec](../019-admin-roles/spec.md) |
| M17 | Analytics | Usage, answer quality, latency aur privacy-safe reports | Future | [020 — Spec](../020-analytics-reporting/spec.md) |
| M18 | Commercial SaaS | Plans, usage limits, quotas, subscriptions aur billing | Future | [021 — Spec](../021-plans-quotas-billing/spec.md) |
| M19 | Distribution | WordPress integration, additional platforms aur hosted deployment | Future | [022 — Spec](../022-platform-distribution/spec.md) |

## Naya feature kaise add hoga?

1. Pehle existing module dhoondo. Jaise “price ke hisaab se filter” M11 mein aayega. Nayi independent responsibility ke liye next unused ID lo. Existing IDs ko renumber mat karo.
2. Spec Kit mein next numbered feature folder banao. [Feature format](feature-template.md) ke fields include karo. Ek feature multiple modules ko reference kar sakta hai.
3. Feature spec ka link yahan add karo. Project-specific activation aur examples relevant project profile mein rakho.
4. Sirf shared rule change hone par master spec revise karo. Technical plan aur tasks feature review ke baad aayenge.

## Feature references

| Feature | Related modules | Record |
|---|---|---|
| Local catalog prototype | M02–M11 | [001 — historical scope](../001-local-catalog-rag/spec.md) |
| Reusable chatbot requirements | M01–M11, optional feature boundaries | [002 — draft](spec.md) |
| Platform boundaries | M01–M19 | [003 — Architecture](../003-core-architecture/spec.md) |

## Conversation work after the first local pilot

[Code audit](audit.md) · [023–032 feature register and individual checklists](roadmap.md)

The register maps each feature to existing responsibilities. Public CMS excerpts are active for the Winkies pilot. The independent policy demo, file uploads, saved history and hosted distribution remain separate.
