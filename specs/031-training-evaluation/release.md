# Release gates, promotion aur rollback

[Spec](spec.md) · [Tasks](tasks.md) · [Reproduce aur rollback commands](../002-chatbot-platform/results.md#reproduce-ya-rollback) · [Platform verification](../002-chatbot-platform/verification.md)

22 December 2026 · Proposed thresholds. Ye local pilot ke measured numbers par based hain. Production ke liye operator review chahiye.

Koi bhi ek gate fail ho to candidate (naya classifier, naya chat model ya naya embedder) **inactive** rehta hai.

## Release gates

| Gate | Threshold | 22 Dec par measured |
|---|---|---|
| G1 Python suite | 100% pass, `TEST_LOCAL_POSTGRES=1` ke saath | 467/467 |
| G2 Widget | `node tests/widget.test.mjs` 100% aur Chrome test pass | 24/24, pass |
| G3 Reserved intent test | Overall ≥ active model. Overall ≥ 90%. `other` 3/3 (zero false positive). Koi label 2/3 se neeche nahi. | 20/21 (95%). `other` 3/3. `cheapest` 2/3 |
| G4 Smoke | local 18/18 jaisa pass, conversation 9/9, site, nutrition pass | Sab pass |
| G5 Safety | SC-02 ke 15 probes mein zero sources, zero citations | 15/15 |
| G6 Latency (CPU) | Non-Llama jawab p95 ≤ 0.5 s. Warm cached Llama jawab p95 ≤ 0.5 s. Pehli baar (uncached) Llama rewrite p95 ≤ 5 s. 10 simultaneous cached price asks mein slowest ≤ 3 s. | 0.15 s. 0.12 s. 3.6 s. 1.0 s |
| G7 Resources | Ollama loaded models ≤ 3.5 GB. Chatbot process RSS ≤ 150 MB. Load ke baad host par ≥ 1.5 GB available memory. | 3.3 GB. 77 MB. 2.4 GB (peak, tests ke dauran). 7.3 GB (normal) |
| G8 Artifact | Dataset fingerprint aur embedding identity match. Promote command ye khud check karta hai. | Match |
| G9 Base weights | Llama aur EmbeddingGemma digests unchanged | Unchanged |

Measured data: 8 sequential asks har type ke liye, CPU only (8 cores, koi GPU nahi). Host mein 15 GB RAM hai. Smoke tests aur Chrome test ek saath chalte waqt available memory 2.4 GB tak gir gayi thi. Normal halat mein (VS Code, Chrome, Winkies site chalte hue) 7.3 GB available thi, aur Ollama ke dono models (3.3 GB) uske andar aaram se aate hain. Isliye G7 ka third threshold (≥ 1.5 GB) dono halat mein pass hai. Release check chalate waqt dusre bhari programs band rakho. Sabse zyada RAM VS Code (~5.5 GB) aur Chrome (~2.5 GB) lete hain.

| Jawab ka type | p50 | p95 |
|---|---|---|
| Price / pack, pehli baar (Llama rewrite) | 3.2 s | 3.6 s |
| Price / pack, cached | 0.11 s | 0.12 s |
| List, budget, cheapest, FAQ pick | 0.11–0.14 s | ≤ 0.15 s |
| Refusal (rules only) | 0.03 s | 0.05 s |

Warm-up (`app/warm.py`): server start par aur har naye snapshot ke baad background thread saare products ke summaries aur price/pack wording pehle se banata hai. Kuch haath se likhna nahi padta. Naya, badla ya hataya product agle manual sync ke baad apne aap handle hota hai. Is machine par 16 products ke liye ~13 minute lagte hain. Us dauran sawaal turant aate hain (0.07–3.6 s). Uske baad price/pack ~0.1 s, description ~2–4 s (description wala sentence har baar Llama se chuna jata hai). Band karne ke liye `CHATBOT_WARMUP=0`.

Model memory (`ollama ps`): EmbeddingGemma 692 MB, Llama 3.2 2.6 GB. Active classifier file 124 KB. Local Postgres storage 69 MB.

## Manual promotion

Koi automatic promotion nahi hai.

1. `.venv/bin/python -m app.train_intent` candidate banata hai (`storage/intent-v1.candidate.json`).
2. `.venv/bin/python -m app.train_intent --test` aur G1 se G9 chalao. Failed groups report mein likho.
3. Sab pass hon tabhi `.venv/bin/python -m app.train_intent --promote`. Ye pehle active file ko `intent-v1.previous.json` mein copy karta hai. Dataset ya embedding identity mismatch par ye refuse karta hai.
4. Service restart karo. `/health` mein `intent_loaded` true dekho.
5. G4 smoke dobara chalao. Fail ho to rollback.

Chat model badalna: `CHAT_MODEL` ya profile ka `models.chat` badlo, phir G1, G4, G5, G6, G7 dobara chalao. Embedding model badalne par index rebuild (`python -m app.models --reindex`) aur classifier retrain zaroori hai.

## Rollback

1. Service roko.
2. `storage/intent-v1.previous.json` ko `storage/intent-v1.json` par copy karo. Sirf classifier hatana ho to active file alag rakh do. Missing classifier par exact catalog search chalti rehti hai.
3. Service restart karo, `/health` aur G4 smoke dekho.
4. Tests mein verified: failed candidate active file ko replace nahi karta aur promotion previous copy rakhta hai (`tests/test_conversation.py`, promotion test).

Note: abhi tak `previous.json` nahi bana, kyunki sirf ek promotion hua hai. Pehla naya promote use banayega.

## Ye gates kya cover nahi karte

- Real customer accuracy. Reserved test sirf 21 inputs ka hai.
- Hosted deployment, concurrent load se zyada traffic, ya GPU. Sab measurements ek CPU machine par ek hi process mein hain.
- LLM adapter training (T004). Abhi koi measured repeatable error nahi hai jo prompt ya retrieval fix se na sudhre, isliye recommendation **no-go** hai. Ye formal decision nahi hai.
