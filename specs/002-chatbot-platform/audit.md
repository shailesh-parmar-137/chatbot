# Winkies conversation audit

[Current pilot results and open gaps](results.md)

21 December 2026 · Baseline `b72ef60` · [Platform](spec.md) · [Implementation sequence](roadmap.md)

## Visitor ko abhi kya milta hai?

PostgreSQL mein imported records aur pgvector search dono kaam karte hain. Catalog ka lexical filter embedding se **pehle** lagta hai. Isliye natural wording ka ek extra word bhi relevant product ko candidates se hata sakta hai. Brand introduction ek fixed response tha. Database refresh se Llama ke weights change nahi hote.

## Code trace

| Area | Baseline evidence | Gap aur decision |
|---|---|---|
| M01 project | [access](../../app/access.py), [projects](../../app/projects.py), [profile](../../projects/winkies.toml) | Runtime profile RLS se milta hai. Default deployment Winkies hai. Doosre clients ka self-service onboarding pending. |
| M02 import | [sync](../../app/sync.py), [products](../../app/connectors/synnnc.py), [CMS](../../app/connectors/pages.py) | Manual GET, approved host aur paths. Active variant ke baad attributes fallback hain. Multiple active sizes ko single value assume nahi kar sakte. |
| M03 knowledge | [store](../../app/store.py), [migration 007](../../migrations/007_sections.sql) | Complete snapshot, checksums, scoped tables aur model compatibility working. Section indexing aur product counts alag hain. |
| M04 search | [query](../../app/rag/query.py), [retrieval](../../app/rag/retrieval.py) | Set inclusion ke baad cosine ranking hai. Extra words, paraphrases, budget aur relative comparisons ka gap. Weak match ko strong product ka score kabhi na mile. |
| M05 answers | [answers](../../app/rag/answers.py), [site](../../app/rag/site.py) | Price aur pack structured labels se bante hain. Description selector ko actual sawaal ki jagah product name se bana prompt milta hai. CMS verbatim hai aur uski citation assembly alag hai. |
| M06 models | [provider](../../app/provider.py), [Ollama](../../app/providers/ollama.py) | EmbeddingGemma embeddings banata hai. Llama sentence index select karta hai. Model output raw display nahi hota. Second provider, free conversation aur LLM fine-tuning absent. |
| M07 language | [orchestration](../../app/chat.py), [choices](../../app/choices.py) | Auto language tokens, identity regex aur single-use context of a choice. Signed choice original question se bound hai. General follow-ups ka state nahi. |
| M08 UI | [panel](../../widget/panel.js), [embed](../../widget/widget.js) | Greeting browser mein, identity API mein, sources server se. Safe misses visible. Choice, close aur language switch handle hote hain. Widget aur customer launcher separate hain. |
| M09 safety | [privacy](../../app/privacy.py), [API](../../app/main.py), [database](../../app/database.py) | Scope, origin, privacy, no-store aur read-only roles working. Pattern filter imperfect hai. Unknown input ko unrestricted prompt mein bhejna unsafe hoga. |
| M10 quality | [quality cases](../../app/quality.py), [smoke](../../tests/smoke_local.py) | 18 synthetic single turns. Old smoke assumes empty Novo pack. New snapshot has a pack. No benchmark for a shopping thread. |
| M11 products | [catalog tests](../../tests/test_catalog.py) | Name, browse, ambiguity, price, pack, description. Filtered recommendations ko minimum price aur exact pack price ka distinction preserve karna hai. |
| M12, M13 public content | [site search](../../app/rag/site.py), [separate demo](../../app/faq/__init__.py) | Public CMS FAQ and policies indexed. Versioned policy demo isolated. Shipping and refund text empty at inspection. No PDF, CSV or arbitrary crawl. |
| M14 history | [widget](../../widget/panel.js) | Open panel has DOM bubbles. Close clears DOM. No reusable thread state or permanent transcript. Add only expiring references. |
| M15–M18 optional platform | [module register](modules.md) | Feedback, human transfer, member roles, commercial analytics and billing not activated. Operator CLI and local quality reports remain separate. |
| M19 portability | [HTML host](../../examples/embed/index.html) and local Next.js preview | Loopback example and preview available. WordPress packaging, public deployment, cloud keys and hosted access remain outside local pilot. |

## Baseline measured against the existing local copy

Local API and read-only verification used the 21 December staging copy. It contained 16 products with packs, 187 sections including 20 FAQs and 768-dimensional embeddings. No refresh was needed. This sample is a development check, not a training set or a general accuracy claim.

| Check | Expected | Observed before changes |
|---|---|---|
| Short named product weight | Cited pack | Pass |
| Same product with “ka ek packet kitne gram ka hota hai” | Same cited pack | Unavailable |
| “apna introduction do” | Profile identity | Unavailable |
| ₹100 chocolate suggestions | Cited options in budget | Unavailable |
| Cheapest among those results | Lowest starting price in prior set | Unavailable |
| Weight of the chosen item | Same source, current pack | Unavailable |
| Switch to strawberry | Keep cap, drop previous product | Unavailable |
| Unknown mango cheesecake | No fabricated record | Pass |
| Brand launch year | About Us brand milestone | Pass |

**Baseline 3/9** on this deliberately difficult set. Follow-ups had no prior results when the first turn failed. Score each turn separately and require a fresh end-to-end run with no manually injected context. In a separate test, swap prices and change the pack to catch memorized answers.

## Priority and risk

1. Preserve source checks while separating business retrieval from conversation parsing. Keep emergency errors, privacy, origin checks and refusals deterministic.
2. Fit or evaluate a local understanding component only against synthetic examples. Reserve separate evaluation families. Store neither model weights nor staging data in Git.
3. Resolve a budget with decimal comparisons over the approved catalog. Never calculate cheapest from a limited vector shortlist. Tie, missing price, stale context and unauthorized project are separate test cases.
4. Keep session state volatile. Language or project change, close, timeout and snapshot replacement invalidate earlier references. Long-term history stays disabled.
5. Measure the end-to-end flows before considering an adapter. A green unit suite, a template or a refreshed index does not establish language-model training.
