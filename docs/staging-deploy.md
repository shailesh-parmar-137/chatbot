# Winkies chatbot: staging deploy guide (Coolify + Vercel)

Abhi sab kuch **local** chal raha hai. Ye doc batata hai ki staging par jaane ke liye kya karna hai.
Live par jaana ek alag, baad ka step hai (end mein likha hai).

**Rule:** staging data sirf **read** hota hai. Chatbot Winkies ke API ko kabhi write nahi karta, aur live data ko haath nahi lagta.

## 0. Ek nazar mein

```
Vercel (Preview)                 Coolify (staging server)
winkies-customer  ── script ──▶  chatbot (FastAPI)  ──▶  Postgres + pgvector
 (website)                              │
                                        ├──▶ Winkies staging API (read-only sync)
                                        └──▶ AI provider (Gemini / Groq) over HTTPS
```

| Cheez | Kahan chalegi |
|---|---|
| Website (`winkies-customer`) | Vercel, Preview deployment |
| Chatbot backend | Coolify |
| Database | Coolify par Postgres (pgvector wala image) |
| AI model | Online provider (Ollama nahi, isliye chhota server chalega) |

## 1. Pehle code mein kya baki hai (developer ka kaam)

Chatbot abhi sirf local ke liye locked hai. Ye 5 cheezein Coolify se pehle honi chahiye.
**Status: abhi nahi bani.**

| # | Kaam | Kahan |
|---|---|---|
| 1 | DB ko network se jodna (abhi sirf local unix socket) | `app/database.py` |
| 2 | `:8010` wala host check hatana, allowed host env se lena | `app/main.py` (`allowed`, `TrustedHostMiddleware`) |
| 3 | `origins` ko env se lena, live/staging domain ke saath | `projects/winkies.toml`, `app/projects.py` |
| 4 | `Dockerfile` aur `docker-compose.yml` | nayi files |
| 5 | Start par migrations + DB roles banana, aur roz ka sync | `migrations/`, `scripts/local-postgres.sh` ka kaam |

Jo kaam **ho chuka hai** aur staging par kaam aayega:

- Koi bhi AI provider (`CHATBOT_PROVIDER=openai_compatible`), chat aur search alag vendor par bhi.
- Website ke links jawab mein (`CHATBOT_SITE_URL`).
- Chat history page badalne par bachi rehti hai.
- Provider busy ho to error page nahi, "busy" message.
- Query vector ka cache (API calls kam).
- Review log aur `app.learn` (real chats se seekhna).

## 2. Staging ke liye tayyari (aapka kaam)

1. **Server:** Coolify wala server. Online AI provider ke saath **2-4 GB RAM** kaafi hai.
2. **Do domain/sub-domain:**
   - Chatbot: jaise `chat-staging.<aapka-domain>`
   - Website preview: Vercel ka preview URL ya staging domain
3. **AI provider key (billing on):**
   - Search (embeddings): Gemini `gemini-embedding-001`
   - Chat: Gemini `gemini-3.1-flash-lite` ya Groq ka chhota model
   - Keys kabhi chat ya Git mein nahi. Sirf Coolify ke Environment mein.
4. **Winkies staging API ka read-only access** (jo abhi local sync mein use ho raha hai).

## 3. Coolify par chatbot deploy

1. Coolify mein naya **Project** banao, naam `winkies-chatbot-staging`.
2. **Postgres add karo:** image `pgvector/pgvector` (Postgres 16+). Password Coolify khud banata hai.
3. **Chatbot service add karo:** Git repo se, `Dockerfile` ke saath (Step 1 #4 ke baad).
4. **Environment variables** (Coolify > Environment):

   | Variable | Value |
   |---|---|
   | `CHATBOT_PROVIDER` | `openai_compatible` |
   | `CHATBOT_WARMUP` | `0` |
   | `CHATBOT_EMBEDDING_MODEL` | `gemini-embedding-001` |
   | `CHATBOT_EMBEDDING_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta/openai` |
   | `CHATBOT_EMBEDDING_API_KEY` | Google key (secret) |
   | `CHATBOT_BASE_URL` | chat provider ka address |
   | `CHATBOT_CHAT_MODEL` | `gemini-3.1-flash-lite` (ya Groq ka model) |
   | `CHATBOT_API_KEY` | chat provider ki key (secret) |
   | `CHATBOT_SITE_URL` | website ka staging address, jaise `https://<preview>.vercel.app` |
   | DB settings | Postgres ka host, port, password (Step 1 #1 ke baad) |

   Alag-alag vendor ki key kabhi mix mat karo. Search wali key sirf search ko jaati hai.
5. **Domain:** chatbot service par `chat-staging.<domain>` set karo. Coolify HTTPS (certificate) khud lagata hai.
6. **Allowed origins:** website ka staging address (Step 1 #3 ke baad).
7. Deploy dabao. Logs mein error na ho, aur `/health` 200 de.

## 4. Pehli baar data bharna (Coolify ke terminal mein)

Ye sab **staging API se read-only** hai:

```bash
python -m app.check_provider        # Embedding, Chat, Wording teeno OK aane chahiye
python -m app.sync                  # staging se products + pages, embeddings Gemini se
python -m app.train_intent          # classifier banao (embeddings ke baad)
python -m app.train_intent --promote
# service restart
```

Dhyan:
- `sync` aur `train_intent` ~1000 embedding requests khate hain. **Billing on** ho, ya free tier mein din mein ek baar hi chalao.
- Sync fail ho jaye to purana verified snapshot chalta rehta hai. Bot nahi tootega.
- Embedding model badlo to dobara sync + train zaroori hai.

## 5. Roz ka sync (Coolify Scheduled Task)

Coolify > Scheduled Tasks mein chatbot service par:

```
0 3 * * *   python -m app.sync
```

Roz raat 3 baje data refresh. Fail hone par bot purane snapshot par chalta rehta hai.

## 6. Website (Vercel) ko jodna

1. `winkies-customer` ko ek **branch** par deploy karo (Vercel Preview URL milega).
2. Site ke chat component (`components/CatalogChat/index.js`) mein abhi `chatOrigin = "http://127.0.0.1:8010"` likha hai. Staging ke liye ise chatbot ke staging address par badalna hoga (env se lena behtar hai). Ye site ka code hai, isliye aap ya site ki team karegi.
3. Chatbot ke `origins` mein ye preview/staging address jodo, warna widget block ho jayega.
4. Chat mein ek **route change** par history rehne wala fix pehle se widget mein hai. Site ke layout ko `app/layout.js` (root) mein le jaane se chat khula bhi rahega (optional).

## 7. Staging par test checklist

Preview URL par ye sab karo:

| Check | Kya dekhna hai |
|---|---|
| Widget khulta hai | "Ask Winkies" button, chat khulta hai |
| Price sawaal | "tea cake price" → sahi price, neeche "View product" link |
| Page sawaal | "contact details do", "winkies kab launch hua" |
| Hindi/Hinglish | "सबसे सस्ता केक", "sasta cake dikhao" |
| Typo | "fruite cake", "cuckes" |
| Missing data | "expiry date" → "data nahi hai", koi galat jawab nahi |
| Route badlo | History bachi rehti hai |
| Mobile (360 px) | Layout toota nahi |
| Doosra domain | Kisi aur site se widget **nahi** chalna chahiye |
| Copy button | Chat copy hoti hai (testing ke liye) |
| Limit | Google dashboard mein usage dekho (aistudio.google.com/rate-limit) |

Phir **2-3 din** review log on rakho:

```bash
python -m app.review
python -m app.learn suggest     # misses dekho, 'ok' mark karo
python -m app.learn apply
```

## 8. Live par jaane se pehle (alag, baad ka step)

Ye **tabhi** jab aap bolo. Live data ko tab tak haath nahi lagta.

1. Billing on (Google), aur limit alerts.
2. Live API ka read-only URL aur key Coolify env mein.
3. Pehla sync live par, aur kuch products ke price live site se match karo.
4. `origins` aur `CHATBOT_SITE_URL` mein sirf live domain.
5. Backup (Postgres) ka schedule.
6. Vercel production deploy, aur pehle ghante mein 20 sawaal khud poochho.

## 9. Rollback

| Kya gadbad | Kya karo |
|---|---|
| Chat kharab | Website se script tag/component hatao, ya Coolify mein chatbot stop. Site chalti rahegi |
| Sync ne galat data diya | Pichla snapshot wapas (DB backup restore) |
| Naya classifier kharab | `storage/intent-v1.previous.json` ko `intent-v1.json` bana do, restart |
| Provider band / limit | Bot "busy" message deta hai. Product ke naam wale sawaal phir bhi chalte hain |

## 10. Jaldi dekhne ki cheezein

- Health: `GET /health`
- Logs: Coolify > service > Logs
- Provider test: `python -m app.check_provider` (`--models` se model list)
- Review: `python -m app.review`
- Local chalana: `./scripts/start.sh` (README dekho)
