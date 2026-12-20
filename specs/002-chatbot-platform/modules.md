# Chatbot modules

[Master specification](spec.md) · [Feature format](feature-template.md)

**Core** ka matlab shared requirement hai. **Pilot** pehle project ka use case hai. **Future** possible features hain, current release ka commitment nahi. Ye list implementation status nahi dikhati.

| ID | Module | Responsibility / features | Scope |
|---|---|---|---|
| M01 | Tenant aur project | Project identity, site permissions, branding, enabled features, data isolation | Core |
| M02 | Data connectors | Approved read-only sources, normalized fields, manual import | Core |
| M03 | Knowledge base | Cleanup, duplicate checks, source metadata, snapshot version, refresh failure recovery | Core |
| M04 | Search aur retrieval | Index, embeddings, relevant passages, exact entity match, confidence aur ambiguity | Core |
| M05 | Answer aur evidence | Verified facts, citations, clarification, conflict handling, unavailable response | Core |
| M06 | Model providers | Search aur answer models ki independent choice, compatibility aur local-only policy | Core |
| M07 | Conversation aur languages | Supported language, single-question clarification, accessible errors | Core |
| M08 | Widget aur integrations | Website embedding, brand appearance, mobile, keyboard, permitted origins | Core |
| M09 | Privacy aur safety | Sensitive fields exclude karna, tenant boundary, unsafe requests aur prompt injection handle karna | Core |
| M10 | Quality aur operations | Sync status, model availability, evaluation questions, regression checks | Core |
| M11 | Product catalog | Product discovery, variant selection, starting price, pack aur description | [Pilot](projects/winkies.md) |
| M12 | FAQ aur policies | Approved FAQ, policy versions, effective dates aur conflict resolution | Future |
| M13 | Documents aur CMS | Approved PDF, CSV, website content aur CMS connectors, page-level sources | Future |
| M14 | Conversation history | Multi-turn context, retention, consent aur deletion rules | Future |
| M15 | Feedback aur support | Helpful rating, unanswered questions aur approved human handoff | Future |
| M16 | Admin aur roles | Project onboarding, membership, operator permissions aur audit history | Future |
| M17 | Analytics | Usage, answer quality, latency aur privacy-safe reports | Future |
| M18 | Commercial SaaS | Plans, usage limits, quotas, subscriptions aur billing | Future |
| M19 | Distribution | WordPress integration, additional platforms aur hosted deployment | Future |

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

**Example** — Agar kal FAQ search aaye toh M12 uska primary module hoga. M02 source read karega, M03 version rakhega, M04 evidence dhoondhega aur M05 cited answer dega. M01 aur M09 ensure karenge ki disabled project ko FAQ content na mile. FAQ ki alag spec mein policy expiry aur conflicting answers jaise cases define honge.
