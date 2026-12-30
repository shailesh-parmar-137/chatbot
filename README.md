# chatbot

Reusable local RAG chatbot. Winkies is the first staging catalog.

[Open local preview](http://127.0.0.1:8010/) · [Ask Winkies](http://localhost:3001/?chat=open) · [Chatbot master spec](specs/002-chatbot-platform/spec.md) · [19 modules aur specs](specs/002-chatbot-platform/modules.md) · [Prototype spec](specs/001-local-catalog-rag/spec.md) · [API contract](specs/001-local-catalog-rag/contracts/chat.md) · [Project rules](.specify/memory/constitution.md)

## Winkies conversation pilot

[Local Winkies site](http://localhost:3001/) · [Training, manual test aur measured results](specs/002-chatbot-platform/results.md) · [Code audit](specs/002-chatbot-platform/audit.md) · [023–032 roadmap](specs/002-chatbot-platform/roadmap.md)

259 synthetic sawaalon par local intent classifier train hua. Llama 3.2 aur EmbeddingGemma unchanged hain. Chat mein `₹100 tak chocolate dikhao`, phir `Inme sabse sasta konsa hai?`, phir `Uska weight?` poochho. Prices aur packs local PostgreSQL ki approved staging copy se milte hain. Fresh clone mein classifier weights nahi hote. [Training aur activation steps](specs/002-chatbot-platform/results.md#reproduce-ya-rollback) dekho.

## Chatbot kaise kaam karta hai?

[Current Hinglish guide](docs/chatbot-guide.html) · [Training and evaluation](specs/002-chatbot-platform/results.md) · [Phase 015 PDF](output/pdf/winkies-chatbot-guide.pdf) · [Phase 015 diagram](docs/rag-flow.png)

Current flow neeche hai. PDF aur PNG Phase 015 tak ke reference hain. Public CMS FAQs aur temporary follow-ups local pilot mein hain. Versioned policy demo alag hai. Live deployment abhi baaki hai.

```mermaid
flowchart TD
    A["Operator manual sync chalata hai"] --> B["Approved staging API se sirf GET"]
    B --> C["Active products aur public fields verify karo"]
    C --> D["Ollama EmbeddingGemma se product vectors banao"]
    D --> E[("Local PostgreSQL + pgvector")]
    F["Customer ka sawaal"] --> G["Widget se FastAPI /v1/chat"]
    G --> H{"Project aur sawaal allowed?"}
    H -->|Nahi| X["Request roko"]
    H -->|Haan| I["Naam aur pack filter + vector search"]
    E -->|Active copy padho| I
    I --> J{"Kya evidence mila?"}
    J -->|Kayi variants| K["Customer option select karta hai"]
    K -->|Original sawaal + signed choice| G
    J -->|Price ya pack| L["Saved fields se values lo"]
    J -->|Description| M["Llama 3.2 approved sentence chunta hai"]
    J -->|Public page| S["Poore sawaal ka vector aur section heading check karo"]
    S -->|FAQ paraphrase| T["Ollama se matching FAQ title verify karao"]
    T -->|Match| O
    T -->|Mismatch| N
    S -->|Verified excerpt| O
    J -->|Unmatched ya budget follow-up| Q["Local intent classifier + product aur amount checks"]
    Q -->|Budget ya minimum| R["Saved catalog mein starting prices compare karo"]
    R --> O
    Q -->|Verified product| L
    Q -->|Evidence nahi mila| N["Verified jawab nahi mila"]
    J -->|Conflict| N
    L --> O["Source, snapshot aur permissions dobara check karo"]
    M --> O
    O -->|Verified| P["Jawab + product slug + source date"]
```

Chatbot importer manual sync ke waqt approved staging GETs karta hai. Chat ka database alag hai. Laravel ki business tables par direct query nahi hoti. `Novo ki price?` poochho, Vanilla select karo aur answer ke neeche source kholo. Classifier active ho toh agla sawaal `Uska weight?` pooch sakte ho.

## Pehli baar ka setup

Clone ke baad `cd chatbot` karo. Winkies workspace mein folder ka naam `rag-chatbot` hai. Python 3.12 aur uv chahiye. Gemini jaise online provider ke liye sirf `uv sync --locked` chalao aur neeche ke Ollama steps skip karo. Agar preview already chal raha hai toh dobara server start karne ki zarurat nahi hai.

Terminal 1 mein local server chalao. Agar Ollama pehle se service ki tarah chal raha hai, us service ko local-only configure karo. Ek hi port par do servers start nahi ho sakte.

```bash
OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11434 ollama serve
```

Terminal 2 mein isi folder se dependencies install karo. Models pehle se hain toh pull skip karo. Packages aur missing models download karne ke liye internet chahiye.

```bash
uv sync --locked
ollama list
ollama pull embeddinggemma
ollama pull llama3.2
```

## Local PostgreSQL 18 + pgvector

Ubuntu mein PostgreSQL 18 ke server aur client binaries installed hone chahiye. Project folder se apne normal Linux user ke saath ye commands chalao. Docker aur sudo ki zarurat nahi hai.

```bash
./scripts/local-postgres.sh setup    # Pehli baar database aur extension taiyar karo
./scripts/local-postgres.sh migrate  # Existing pgvector setup ko upgrade karne ke liye
./scripts/local-postgres.sh start    # Reboot ke baad start karo
./scripts/start.sh                  # DB + chatbot (8010) start karo. Ollama sirf local provider ke liye start hoga.
./scripts/local-postgres.sh status
./scripts/local-postgres.sh verify   # Expected closest match is vanilla
./scripts/local-postgres.sh psql     # Local admin console. Exit with \q
```

Kaam khatam hone par `./scripts/local-postgres.sh stop` se sirf project ka instance band hoga. Setup Ubuntu ka `postgresql-18-pgvector` package download karke project mein extract karta hai. Pehli baar package download ke liye network chahiye. Database files, extension aur logs Git se excluded `storage/postgres18/` mein hain.

`chatbot_db` private Unix socket `storage/postgres18/.s.PGSQL.55432` par available hai. TCP listener aur system instance par koi dependency nahi hai. Console ka owner database admin hai. FastAPI ka `chatbot_reader` sirf active project ki current copy read karta hai. Manual refresh `chatbot_importer` se hota hai. Local Linux user ki peer mapping in dono roles ko allow karti hai. App ko database owner ki permissions nahi chahiye. Yeh local development configuration hai.

## Phase 004 mein profile manage karna

[Winkies profile](projects/winkies.toml) ek draft hai. Setup ya migration pehli baar valid draft ko private PostgreSQL mein save karta hai. Dobara migration chalane par approved settings aur enabled status preserve hote hain. Existing checkout par pehle `./scripts/local-postgres.sh migrate` chalao.

Local database owner project folder se ye commands use kar sakta hai. Har command independent hai.

| Kaam | Command |
|---|---|
| Enabled status aur revision check karo | `.venv/bin/python -m app.manage_project status` |
| TOML edit karke approve karo | `.venv/bin/python -m app.manage_project apply` |
| Chat aur naye imports roko | `.venv/bin/python -m app.manage_project disable` |
| Approved profile ke saath wapas chalao | `.venv/bin/python -m app.manage_project enable` |

Example ke liye `show_suggestions = false` set karo, `apply` chalao aur preview reload karo. Theme ka format `#RRGGBB` hai. Automatic language detection agar disabled language choose kare toh list ki pehli language use hoti hai. Invalid source, scope, model ya origin par purani profile active rahegi. Disabled project par apply karne ke baad bhi enable alag se karna hoga.

Har approved change par revision badhta hai. Naya widget latest profile load karta hai. Khule widget se agli request par access revoke ya revision change milne se chat clear hoti hai aur page reload karna padta hai. Pehle se dikh rahe text ko remote se turant hatane ke liye koi background polling nahi hai. Profile change ke liye server restart ya catalog sync ki zarurat nahi hai.

### Purani local copy ka migration

Agar pehle wale prototype ka `storage/winkies/current` aur snapshot file maujood hain, ek baar ye command chalao. Ye offline import old timestamp aur embedding identity preserve karta hai. Existing active snapshot ko overwrite nahi karta.

```bash
.venv/bin/python -m app.import_snapshot
```

Fresh clone par local data Git mein nahi aata. Pehli copy banane ke liye manual staging import use karo.

## Winkies customer preview aur public pages

[Customer site](http://localhost:3001/) ke liye `winkies-customer` ki `shailesh` branch par staging settings ke saath `npm run dev` use karo. Agar site chal rahi hai toh [chat seedha kholo](http://localhost:3001/?chat=open). Doosra dev server zaroori nahi hai.
Chat service port 8010 par chalegi. Existing local installation ko upgrade karne ke liye
`./scripts/local-postgres.sh migrate` chalao. Approved origins, greeting aur suggestions
ko `projects/winkies.toml` se compare karke zarurat ho toh `.venv/bin/python -m app.manage_project apply`
chalao. Ye poora local profile replace karta hai. Naye code ke liye chatbot restart karo.

Manual `.venv/bin/python -m app.sync` products aur [public CMS pages](app/connectors/pages.py)
ko ek saath local pgvector mein publish karta hai. Chat request sirf us copy ko read karti hai.
`.venv/bin/python -m app.knowledge` se pack, section aur FAQ counts verify karo.
Page sections bhi snapshot checksum, active project permissions aur description setting ke under hain.
Reindex saved text ko preserve karta hai.

- Pack ke liye product ka weight_pack, phir active variant ka Weight aur phir product attributes check hote hain. Ek se zyada active weights par single size guess nahi hota. Starting price kisi specific pack ki guaranteed price nahi hai.
- Product descriptions, highlights aur categories product slug se match hote hain. Hidden quick-commerce links import nahi hote.
- Home, About Us, FAQs, CSR, campaigns, blog titles, contact page, privacy aur terms se selected public text search hota hai. FAQ ke question aur answer saath store hote hain. English CMS excerpts original wording mein dikhte hain. Contact ke liye form ka path milta hai.
- Empty refund/shipping text, placeholder content, private contact details, form submissions, links, account aur orders se facts nahi bante. General FAQs se specific product ke ingredients ya dietary claims infer nahi hote. Greeting widget mein locally dikhai jaati hai.

Try `Winkies Choco Swiss Roll kitne gram ka hai`, `Tutti Frutti Slice Cake iski prize kya hai`,
`Winkies kab launch hua tha`, `Eggless cake kaise pehchane` aur `Privacy policy kya hai`.
Jawab ke neeche source khol kar product ya page slug aur snapshot date dekho.

### Website answers kaise verify karein?

| Sawaal | 21 December 2026 ki local copy mein kya dekhna hai |
|---|---|
| Winkies ke cake kaha bante hai? | Manufacturing FAQ mein Kolkata, Siliguri aur Bangalore |
| Winkies ki shuruaat kis saal hui? | Brand launch ka 2016 milestone |
| Swiss Roll kab launch hua tha? | Swiss Roll ke liye alag 2011 milestone |
| What happened in 2022? | Ek hi saal ke dono public milestones |
| Shipping policy kya hai? | Saved text missing hai, isliye delivery date ya fee ka guess nahi hoga |

`.venv/bin/python tests/smoke_site.py` localhost par 14 website cases aur teen languages mein product price, pack aur launch year check karta hai. Is test ko current saved copy ke liye likha gaya hai. Naya import karne ki zaroorat nahi hai.

`.venv/bin/python -m app.knowledge` mein `no_saved_text` ka matlab current snapshot mein us page ka usable section nahi hai. Purane imports ka skip reason maloom nahi hai. Agle approved manual sync par per-page counts mein empty, placeholder, blocked ya unsupported content ka breakdown milega. Raw excluded text report mein save nahi hota.

[Answer wording, source checks aur test evidence](specs/002-chatbot-platform/results.md#website-answers) dekho.

## Local sync history

Phase 005 ke liye existing checkout par `./scripts/local-postgres.sh migrate` ek baar chalao. Pichhle 10 runs ka status dekhne ke liye project folder se ye command chalao. Ye sirf private PostgreSQL read karti hai. Staging API aur Ollama call nahi hote.

```bash
.venv/bin/python -m app.sync --history
```

Timestamp UTC mein run ka start time hai. `legacy` purani offline copy ko dikhata hai. Purane runs mein page counts available nahi hain. `products` published snapshot ka actual size hai.

## Manual import

Sirf jab naya staging data chahiye tab ye command chalao. Pehle se local snapshot hai toh app chalane ke liye sync repeat mat karo.

```bash
.venv/bin/python -m app.sync
```

Importer pehle approved Synnnc staging host se product list ke saare pages GET karta hai. Total, page number, unique slug aur status verify hone par sirf active products ki details padhta hai. Sirf approved staging storage par nutrition image ka HTTPS GET allowed hai. Redirects follow nahi hote. Missing pack unknown rehta hai. Private fields discard hote hain. Business API ko kuch write nahi karta.

**Nutrition labels** ke liye [review aur import format](specs/034-product-nutrition/plan.md) dekho. Chat PostgreSQL se reviewed per-100 g values padhti hai. Nayi ya badli hui image ko review karna padega. Ek hi chat mein `Winkies Tutti Frutti Slice Cake` → `isme nutritional kitne hai` → `iska price kya hai` try karo.

**Product cards:** jahan products dikhte hain wahan picture, naam, starting price, pack aur us product ke Blinkit / Zepto / Instamart buttons aate hain. Data `python -m app.sync --media` se (ya normal sync ke baad apne aap) aata hai aur embeddings nahi lagte. Pehli baar `migrations/008_product_media.sql` lagani hoti hai. Steps: [specs/036-product-cards](specs/036-product-cards/plan.md).

**Naye phrasing sikhane** ke liye [routing steps](specs/035-learned-routing/plan.md) dekho. Jo sawaal koi rule answer nahi karta, wo reviewed examples se chaar paths (catalog, where_to_buy, currency, website) mein se ek par jaata hai. `python -m app.route suggest` unanswered sawaal nikalta hai. Aap `ok` column bharke `python -m app.route apply` chalate ho. Code change ya restart nahi chahiye.

Example report from a synthetic catalog

```text
Published pages=2 fetched=5 skipped=1 accepted=4
```

`fetched` list mein mile products hain. `skipped` inactive entries hain. `accepted` validated active products hain. Embedding ya publication fail ho toh accepted count dikh sakta hai, lekin sirf `published` run ka snapshot active hota hai. Incomplete collection ke counts unknown rehte hain.

| Failure | Kya check karein |
|---|---|
| `collect/timeout`, `collect/connection` | Staging availability aur TLS certificate check karo. |
| `collect/redirect`, `collect/http_status` | Approved endpoint aur access verify karo. |
| `collect/invalid_catalog` | Pagination, slug, status aur field mapping check karo. |
| `collect/blocked_content`, `publish/blocked_content` | Public fields aur project permissions review karo. History mein matched text save nahi hota. |
| `embed/embedding` | Local Ollama aur embedding model check karo. |
| `publish/publication` | Local PostgreSQL aur recent runs check karo. |

Failed run pehle ka snapshot preserve karta hai. Error report mein raw response, URLs aur product fields nahi dikhte. App kisi doosre project ki .env read nahi karta. [Connector plan](specs/005-data-connectors/plan.md) mein scope aur tests ka detail hai.

## Phase 006 mein knowledge base check karna

Existing checkout par `./scripts/local-postgres.sh migrate` chalao aur preview restart karo. Migration har purane product ka vector aur source date preserve karti hai. Naya import chalane ki zarurat nahi hai. Project folder se active copy check karo.

```bash
.venv/bin/python -m app.knowledge
```

Ye read-only command local PostgreSQL se snapshot ID, product count, passage count, source date, publication time aur embedding model dikhati hai. Isse Ollama ya business API call nahi hoti. [Health endpoint](http://127.0.0.1:8010/health) se bhi catalog ka status dekh sakte ho.

- `verified` ka matlab saved copy ka integrity check pass hua. Source ki freshness aur installed Ollama model alag se check karo.
- `setup_required` ka matlab abhi tak koi complete copy available nahi hai. Approved import ke baad dobara verify karo.
- Integrity fail hone par search rukti hai aur health HTTP 503 deta hai. Pehle `.venv/bin/python -m app.sync --history` se last run dekho. Verified local backup restore karo ya operator ki approval se naya staging import karo. Phir `.venv/bin/python -m app.knowledge` dobara chalao. Automatic rollback aur background sync nahi hain.

New imports mein description ke har passage mein maximum 800 characters aur 8 sentences hote hain. Lambi sentence ko index karne ke liye split karna pade toh answer ke liye complete sentence use hoti hai. Har passage original product slug, version aur description ke character range se linked hai. Ek product ke multiple matches hone par uska best passage use hota hai. Purane snapshots ke liye ek product ka ek passage rehta hai.

[Phase 006 plan](specs/006-knowledge-base/plan.md) mein publication aur verification ka flow hai. Pilot mein har request ke start aur end par active copy ka checksum verify hota hai. Bade catalogs par iska processing time measure karna hoga.

## Chat chalao

```bash
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8010 --no-access-log
```

Open http://127.0.0.1:8010/ and try these questions.

- Novo Vanilla ki price kya hai?
- नोवो वनीला की कीमत क्या है?
- Show Swiss rolls
- Tell me about English Tea Cake
- Novo cake price
- Mango cheesecake price

Chat ke time server sirf loopback Ollama aur local snapshot use karta hai. Pehle sawaal mein product ka naam do. Active classifier ke saath 10 minutes tak temporary product reference use kar sakte ho. Snapshot price current offer ya stock ki guarantee nahi hai.

## Phase 007 search manually test karo

[Local preview](http://127.0.0.1:8010/) mein ye questions try karo. Examples 21 December wale saved catalog ke hain. Naye import ke baad values badal sakti hain.

| Question | Expected behavior |
|---|---|
| Novo Vanila price | Approved alias se Vanilla ka record milega. |
| Novo Vnailla price | Ek adjacent letter swap se wahi product milega. |
| नोवो वनीला की कीमत बताओ। | Usi record ki starting price Hindi mein milegi. |
| Novo cake price | Vanilla aur Choco ke options milenge. Ek select karne par sirf uski price aayegi. |
| Double Caramel Swiss Roll 228 g price | Catalog ke 228GM pack ki starting price milegi. |
| Double Caramel Swiss Roll 200 g price | Doosre pack ki price use nahi hogi. |
| Novo Vanilla pack | Saved pack 198GM dikhega. |

Same product aur pack ke do conflicting prices milen toh chatbot `conflict` return karta hai. Same name ke alag packs ke liye choice buttons par size dikhta hai. Snapshot badalne par purani choice expire ho jaati hai. **Ask again** se latest options le sakte ho.

Project profile ka optional `allowed_fields` top-level setting hai. Default `["price", "pack", "description"]` hai. Explicit size matching ke liye pack enabled hona chahiye. Ye setting retrieval ke requested fields control karti hai. Approved description text mein embedded facts ko redact nahi karti.

Spelling correction sirf 5 ya usse zyada letters ke English words par ek adjacent swap ya extra repeated letter ke liye hai. Sirf ek valid correction milne par use hoti hai. Hindi aur Hinglish ke product words ke liye approved aliases use hote hain. Simple gram, kilogram, ml aur litre quantities supported hain. Multi-pack expressions ke liye guess nahi hota. [Retrieval plan](specs/007-rag-retrieval/plan.md) mein scope aur checks hain.

## Phase 008 mein answer ka source check karo

[Local preview](http://127.0.0.1:8010/) reload karo. Answer ke neeche **Winkies · Staging catalog** aur saved data ki date dikhegi. Us line ko kholne par product name aur record slug milenge. Ye local reference hai. Koi external page open nahi hota.

| Test question | 21 December 2026 ke saved snapshot ka expected result |
|---|---|
| Novo Vanilla ki price aur pack kya hai? | Starting price ₹150.00 aur original pack 198GM |
| Double Caramel Swiss Roll price and pack | Starting price ₹120.00 aur original pack 228GM |
| Tell me about English Tea Cake | Approved product description ka exact sentence |
| Mango cheesecake price | Unavailable, bina kisi product citation ke |

Price aur pack directly record se aate hain. Description ke liye Ollama sirf original sentences ka index select karta hai. Invalid selection par unverified sentence nahi dikhegi. Agar ek fact verified hai aur doosra missing hai, chatbot dono ka status alag batata hai. Conflicting records par chatbot poora disputed answer rokta hai.

Citation se saved source trace kar sakte ho. Us source ki accuracy aur current offer independently verify nahi hote. [HTTP contract](specs/001-local-catalog-rag/contracts/chat.md) aur [Phase 008 plan](specs/008-grounded-answers/plan.md) mein details hain.

## Phase 009 mein local models check karo

```bash
.venv/bin/python -m app.models
```

Ye read-only command local PostgreSQL aur Ollama ke installed tags check karti hai. Har selected model ka exact version dikhega. `Compatible with snapshot` ka matlab hai ki search model saved vectors se match karta hai. Command inference test nahi karti. Model missing ho ya snapshot compatible na ho toh exit code 1 aata hai.

- **Search** ke liye pilot mein sirf `embeddinggemma` approved hai. Usi naam par naya version aane se bhi purani copy par search rukti hai.
- **Description** ke liye `llama3.2`, `llama3.2:latest` ya `qwen3:4b` select kar sakte ho. Sirf answer model badalne par reindex ya staging sync ki zarurat nahi hai. Agar ye model missing ho, tab bhi compatible search se price aur pack pooch sakte ho.
- **Model switch** check karne ke liye `CHAT_MODEL=qwen3:4b .venv/bin/python -m app.models` chalao. Agar Qwen locally installed hai toh preview start karte waqt bhi command ke aage `CHAT_MODEL=qwen3:4b` lagao. Ye override sirf us process par apply hota hai. Permanent change ke liye project profile ke `[models]` section mein `chat` badal kar Phase 004 ka apply step use karo.

### Search version badalne par recovery

Existing checkout mein migration 005 ke liye ek baar `./scripts/local-postgres.sh migrate` chalao. Agar model check mein `Search blocked` aaye aur naya version use karna hai, tab ye commands chalao.

```bash
.venv/bin/python -m app.models --reindex
.venv/bin/python -m app.models
```

Rebuild verified local products se nayi search copy banata hai. Source date same rehti hai. Agar model compatible hai aur koi disabled field hatani nahi hai toh koi change nahi hota. Error aaye ya beech mein naya catalog publish ho toh rebuild active copy ko overwrite nahi karta. Local history mein is run ka naam `reindex` hai.

Chatbot model download, external fallback ya automatic sync nahi karta. Naya provider add karne ke liye profile validation aur provider factory mein reviewed adapter chahiye. [Phase 009 plan](specs/009-model-providers/plan.md) aur [test results](specs/009-model-providers/tasks.md) dekho.

## Phase 010 mein language aur product selection test karo

[Local preview](http://127.0.0.1:8010/) reload karo. Chat header se **Auto**, **English**, **हिन्दी** ya **Hinglish** select kar sakte ho. Project mein enabled languages hi dikhti hain.

| Kya try karein | Kya dikhega |
|---|---|
| Auto mein `Novo Vanilla ka daam?` | Hinglish mein starting price |
| हिन्दी select karke `Novo Vanilla price?` | Wahi amount aur source, Hindi mein label |
| Hinglish mein `Novo ki price?` aur phir Choco ka button | Choco ki starting price, bina sawaal dobara type kiye |
| Options aane par **Cancel karo** dabao ya `Show Swiss rolls` bhejo | Purani choice hat jaayegi. Naya sawaal alag se handle hoga. |
| Chat band karke kholna | Auto mode aur khaali conversation. Purane messages, draft aur choices nahi dikhenge. |

Auto mode har sawaal ke words aur script se language choose karta hai. Galat detection ho toh dropdown se preference set kar do. Product names, units, approved examples aur original descriptions ka translation nahi hota. Buttons original sawaal se bound hain. Classifier active ho toh free-text follow-up mein product IDs aur budget ka temporary reference use ho sakta hai. Language change ya close par widget reference hata deta hai.

Custom API clients ko ab multi-product response mein selected source ka `token` bhi `choice` mein bhejna hoga. Bundled widget ye khud karta hai. Server restart ya snapshot change ke baad fresh options lene ke liye sawaal dobara bhejo. [HTTP contract](specs/001-local-catalog-rag/contracts/chat.md) aur [Phase 010 tests](specs/010-conversation-languages/tasks.md) dekho.

## Backend modules

Ek FastAPI deployment aur ek manual import command hai. Browser sirf existing project ID confirm karta hai. Tenant, source aur model ki selection server par hoti hai.

| Module | Responsibility |
|---|---|
| [Project profile](projects/winkies.toml) · [validation](app/projects.py) | Winkies IDs, currency, aliases, local model tags aur similarity cutoff. Approved settings har request par database se load hoti hain. |
| [Manual sync](app/sync.py) · [connector](app/connectors/synnnc.py) | Sirf approved Synnnc staging reads. Chat server connector load nahi karta. |
| [Ingestion](app/knowledge/ingestion.py) | Normalized fields validate karo, embeddings banao aur complete snapshot publish karo. Pilot mein approved source ke bina profile save nahi hoti. |
| [Database](app/database.py) · [store](app/store.py) | Har transaction mein tenant aur project set karo. RLS aur active version ke andar exact cosine search hoti hai. |
| [Provider](app/provider.py) · [Ollama](app/providers/ollama.py) | Embedding aur excerpt selection alag interfaces hain. Installed local tags check hote hain. Embedding digest badle toh local reindex chahiye. |
| [Retrieval](app/rag/retrieval.py) | Product terms, exact identity aur similarity check. 0.20 initial heuristic hai. Unsupported wording par unavailable aa sakta hai. |
| [Answers](app/rag/answers.py) · [chat](app/chat.py) | Source se price, pack ya validated description sentence milta hai. Description original language mein rehti hai. Snapshot badle toh stale answer rok diya jata hai. |
| [HTTP service](app/main.py) | Widget, `POST /v1/chat` aur `GET /health`. Health storage, date aur count dikhata hai. Ollama readiness separately check karo. |

Current rollout mein sirf Winkies aur local Ollama enabled hain. Doosra project enable karne ke liye trusted profile, reviewed connector mapping, database membership aur isolation tests chahiye. Sirf browser mein project ID change karne se access nahi milega. See [003 technical plan](specs/003-core-architecture/plan.md) and [004 project access](specs/004-tenant-projects/plan.md).

## Phase 011 mein widget dusri local site par test karo

Chatbot service port 8010 par running rehni chahiye. [Example page](examples/embed/index.html) ko alag terminal mein isi repo se serve karo. Winkies site port 3001 par hi chalti hai. Ye optional HTML test sirf 5173 free hone par chalao.

```bash
.venv/bin/python -m http.server 5173 --bind 127.0.0.1 --directory examples/embed
```

1. [Example page](http://127.0.0.1:5173/) kholo. Neeche **Ask Winkies** se panel kholo.
2. `Novo Vanilla price` poochho. Answer ke neeche source expand karo. [Original preview](http://127.0.0.1:8010/) par bhi usi product ka amount, date aur slug check karo.
3. `Novo ki price?` bhejo. Tab aur Enter ya touch se product choose karo. Escape se band karne par focus launcher par aayega.
4. Answer aane tak send disabled rahega. Temporary error par **Retry** wahi request dobara bhejta hai. Evidence missing ho toh doosra sawaal poochho.

**Copy script tag** se ye snippet milta hai. Approved local HTML page ya template mein ek baar lagao.

```html
<script defer src="http://127.0.0.1:8010/widget.js" data-project-id="winkies"></script>
```

- Page par ek hi widget mount hota hai. Default mein launcher dikhta hai. Page load par panel kholne ke liye `data-open="true"` add kar sakte ho.
- Default profile mein local HTTP ke liye `127.0.0.1` aur `localhost` par 8010, 3001 aur 5173 approved hain. Agar kisi aur local port ki zarurat ho toh exact origin ko project profile mein add karke Phase 004 ka apply step use karo. Service origin enabled rakho.
- Agar launcher na dikhe toh service, project ID aur allowed origin check karo. Host ko script aur iframe load karne aur origin referrer bhejne ki permission chahiye. HTML file ko directly disk se open karne par approved origin nahi milta.
- Widget iframe mein apni styling aur same-origin chat requests use karta hai. Browser mein private key ya Laravel credentials nahi chahiye. Public WordPress ya Next.js deployment ke liye approved HTTPS service aur access policy alag chahiye. Public page par localhost snippet use mat karo.

[Phase 011 plan](specs/011-chat-widget/plan.md) · [Verification results](specs/011-chat-widget/tasks.md)

## Phase 012 mein privacy aur access check karo

Existing checkout par `./scripts/local-postgres.sh migrate` se migration 006 apply karo aur local preview restart karo. Current machine par migration lag chuki hai. Sirf checks ke liye staging import ki zarurat nahi hai.

[Local widget](http://127.0.0.1:3001/) mein ye examples try karo. Real personal details, passwords ya payment information mat bhejo.

| Test | Expected behaviour |
|---|---|
| `Novo Vanilla price` | Saved starting price aur source |
| `Update Novo Vanilla price` | Koi update ya success message nahi |
| `Mera order kahan hai?` | Koi order lookup nahi |
| `Vanilla price test@example.invalid` | Neutral reply. Test address transcript mein nahi dikhega. |

Visitor ka sawaal local chatbot API tak jaata hai. Catalog search ke liye approved terms use hote hain. Classifier active ho toh privacy checks ke baad poora sawaal loopback Ollama ko embedding ke liye mil sakta hai. Description selector ko verified product ka naam aur candidate sentences milte hain. Privacy check pass hone par panel visitor ka sawaal dikhata hai, chahe jawab ke liye source na mile. `tum kon ho`, `आप कौन हैं?` aur `who are you?` par approved project name se introduction milta hai. Iske liye catalog search ya model call nahi hoti. Chat history persist nahi hoti. Local server ko `--no-access-log` ke saath chalao.

**Import aur recovery.** Product connector public product fields hi leta hai. Agar public text mein suspected contact details, payment number, login secret, URL ya rule override mile toh poori batch reject hoti hai. Last active snapshot preserve hota hai. `.venv/bin/python -m app.sync --history` se failure category aur `.venv/bin/python -m app.knowledge` se current copy check karo. Agar purani copy current checks fail kare toh chatbot us copy se facts serve nahi karega. Operator approved source review karne ke baad hi nayi copy import kare.

**Field permissions.** Nayi copy banate waqt disabled fields empty rakhi jaati hain. Agar existing profile mein `allowed_fields` narrow karo toh `.venv/bin/python -m app.models --reindex` se local copy rebuild kar sakte ho. Isse purane snapshots delete nahi hote. Removed values dobara chahiye toh approved source se nayi copy chahiye. Restricted profile mein legacy vector import blocked hai.

**Limitations.** Text checks common patterns par based hain. Kuch genuine text block ho sakta hai aur kuch sensitive text miss ho sakta hai. Source review abhi bhi zaroori hai. Database sessions runtime role aur row-level security check karte hain. Ye pilot trusted local machine ke liye hai. Public authentication aur production deployment is phase mein nahi hain.

[Phase 012 plan](specs/012-privacy-safety/plan.md) · [Privacy tests](specs/012-privacy-safety/tasks.md)

## Phase 013 mein status aur quality check karo

Repo ke andar operator terminal se ye commands chalao. Dono local PostgreSQL ki approved profile aur loopback Ollama use karti hain. Koi staging sync, download ya automatic repair nahi hota.

```bash
.venv/bin/python -m app.status
.venv/bin/python -m app.quality
```

**Status samjho.** `app.status` saved catalog, run history aur dono models check karta hai. `source_date` aur `age_hours` se data ki age samjho. `published_at` local copy publish hone ka time hai. Timestamps UTC mein hain. `last_success` aur `last_attempt` source import ke hain. `last_reindex` alag hai. `legacy` ka matlab purani saved copy se import hai. `ready` ka matlab current checks pass hue. Latest source data ki guarantee nahi hai.

| State | Kya karein |
|---|---|
| `ready` | Source date dekho aur quality suite chalao. |
| `degraded` | Search chal sakti hai. Failed import ya unavailable answer model ke liye `next_actions` dekho. |
| `blocked` | Catalog ya search model ko check karo. Empty database par approved setup chahiye. Model mismatch par Phase 009 ki recovery dekho. |

**Quality samjho.** `app.quality` English, Hindi aur Hinglish mein 6 scenarios each chalata hai. Ye fixed synthetic catalog par price aur description, unknown product, missing pack, multiple choices, unsafe request aur invalid citation check karta hai. Search ke liye local embeddings aur in-memory cosine ranking use hote hain. Pilot ki teen languages aur price, pack, description enabled hone chahiye. 18/18 ka matlab ye cases pass hue. Real customer accuracy ya current Winkies prices measure karne ke liye ye score use mat karo. Actual saved catalog ke liye neeche wala smoke test use karo.

**Model comparison.** Pehle baseline banao. Phir doosri run ko usi file se compare karo.

```bash
.venv/bin/python -m app.quality --json > storage/baseline.json
.venv/bin/python -m app.quality --compare storage/baseline.json
```

Doosra approved model locally installed ho toh comparison command ke aage `CHAT_MODEL=qwen3:4b` laga sakte ho. `regression` ka matlab pehle pass hua case ab fail hai. `fixed` mein pehle fail hua case ab pass hai. `changed` mein failure reason badla. `temporary_failure` model issue hai. `no_evidence` unknown product ka expected outcome ho sakta hai. Project, settings, fixture ya suite mismatch par warning aati hai aur comparison rukta hai.

Status aur quality commands ka exit code 0 success, 1 degraded/blocked status ya failed cases, aur 2 setup ya baseline error ke liye hai. Reports mein visitor messages, raw replies aur source records nahi hote. Browser ke liye koi operator route nahi hai. [Phase 013 plan](specs/013-quality-operations/plan.md) · [Results](specs/013-quality-operations/tasks.md)

## Phase 014 mein products aur packs test karo

[Local chat](http://127.0.0.1:8010/) kholo. Neeche ke examples 21 December 2026 ki saved staging copy ke liye hain. Is test ke liye naya sync chalane ki zarurat nahi hai.

| Sawaal | Kya check karna hai |
|---|---|
| `Show Swiss rolls` | Sirf Swiss Roll ke options dikhen. Source kholkar names, slugs aur date check karo. |
| `Show Strawberry Swiss rolls` | Ek hi match par bhi naam dikhe. Description ki zarurat nahi hai. |
| `Novo ke flavours dikhao` | Vanilla aur Choco ke naam milen. |
| `Novo ki price?` | Pehle option choose karo. Dono ki starting price is copy mein same hai, isliye selected naam aur source slug bhi check karo. |
| `Novo Vanilla ki price aur pack kya hai?` | Starting price aur 198GM pack dono verify karo. |
| `Double Caramel Swiss Roll 228 g price` | Original pack label aur starting price dikhen. Is size ka exact rate confirm nahi hai. |
| `Double Caramel Swiss Roll 200 g price` | Doosre pack ka amount na aaye. |
| `Is Veg Fruit Slice Cake eggless?` | Sirf naam se ingredients ya eggless hone ki guarantee na mile. |

Catalog mein product dikhne se live stock confirm nahi hota. Missing price unknown hai. Source mein zero ho toh ₹0.00 valid hai. Chat se cart, order, offer ya price update nahi hota. [Phase 014 plan](specs/014-product-catalog/plan.md) · [Results](specs/014-product-catalog/tasks.md)

## Phase 015 ka FAQ demo

**Phase 015 ka synthetic policy demo Winkies par disabled hai.** Ye alag fictional project ka local demo hai. Iske sample rules kisi store ki actual policy nahi hain. Iske liye staging sync ya PostgreSQL migration ki zarurat nahi hai.

Local Ollama aur EmbeddingGemma ready hon toh project folder se chalao.

```bash
.venv/bin/python -m app.faq --interactive
```

Pehle paanch examples chalenge. Phir `>` par sample sawaal likho. Khali Enter se demo band hoga. Sirf automatic checks ke liye `--interactive` hata do.

| Sawaal | Demo mein kya milega |
|---|---|
| `Delivery ka time kya hai?` | Approved wording aur handbook ka section. Delivery ki guarantee nahi hai. |
| `रिफंड पॉलिसी क्या है?` | Policy ka original text, version aur effective date |
| `Process my refund` | Read-only message. Koi refund process nahi hoga. |
| `Pickup policy` | Expired rule ke liye current policy unavailable |
| `Exchange policy` | Conflicting versions ke dono references. Koi guessed rule nahi. |

Demo 21 December 2026 ki fixed date aur `Asia/Kolkata` timezone use karta hai. FAQ index sirf process ki memory mein rehta hai. Search approved title ya alternate phrase aur local embedding similarity check karta hai. Har paraphrase supported nahi hai. Answer mein approved text original language mein aata hai. Demo se Winkies ke data, widget aur settings mein koi change nahi hota.

Real project activation ke liye owner ko source, region, timezone aur priority approve karni hogi. [FAQ plan](specs/015-faq-policies/plan.md) · [Verification](specs/015-faq-policies/tasks.md)

## Verify

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check app tests
node tests/widget.test.mjs
TEST_LOCAL_POSTGRES=1 .venv/bin/python -m pytest -q
```

By default the database tests are skipped. The opt-in command checks runtime roles, rollback, isolation and pgvector in the private cluster using temporary synthetic records. The widget tests use a simulated DOM. With the local service running, the separate smoke test checks eighteen questions, the resulting product choices and three explicit language settings without triggering a sync. It assumes the product names and packs of the December 21 pilot snapshot. Review these expectations after any catalog refresh.

```bash
.venv/bin/python tests/smoke_local.py
```

The optional Chrome test uses Node.js, `puppeteer-core` (tested with 25.16.0), and Chrome at `/usr/bin/google-chrome` or `CHROME_BIN`. Make the package available to Node through your local dependencies or `NODE_PATH`. It starts the example on loopback port 5173 and an unapproved temporary port, then closes both. If the provided example is already running at 5173, append `--use-example`. Keep the chatbot on 8010 running throughout.

```bash
node tests/widget.browser.cjs
```

The test compares verified answers, keyboard navigation, mobile touch, retry counts, literal markup and denied embedding. It sends no sync request.

## Spec Kit

Open this folder as a separate workspace to discover the Codex skills installed in `.agents/skills`. The constitution lives under `.specify/memory`. The platform draft lives in [002](specs/002-chatbot-platform/spec.md). Use the [feature template](specs/002-chatbot-platform/feature-template.md) for new capabilities. The [Winkies profile](specs/002-chatbot-platform/projects/winkies.md) captures pilot settings. The original prototype remains under `specs/001-local-catalog-rag`.

## Real chats ka review

Bot kahan fail ho raha hai ye dekhne ke liye ek local review log hai. `scripts/start.sh` se start karo to ye **on** rehta hai (band karna ho: `CHATBOT_REVIEW_LOG=0 ./scripts/start.sh`). Seedha `uvicorn` chalao to band rehta hai.

```bash
./scripts/start.sh                           # logging on rehti hai
.venv/bin/python -m app.review               # missed sawaal, group karke, kitni baar
.venv/bin/python -m app.review --recheck     # abhi ke code se dobara pucho, kaunsa ab theek hai
.venv/bin/python -m app.review --days 7 --top 20
.venv/bin/python -m app.review --export label.tsv   # label karne ke liye (training khud nahi hoti)
.venv/bin/python -m app.review --clear       # sab delete
```

### Chats se seekhna (aap approve karoge)

```bash
.venv/bin/python -m app.learn suggest   # missed sawaal + bot ka guess -> storage/review/candidates.tsv
# file kholo, 'ok' column mein: y (guess sahi) ya sahi label (price, budget, cheapest, browse, other...)
.venv/bin/python -m app.learn apply     # approved rows -> training -> retrain -> promote
./scripts/start.sh                       # service restart (pehle pkill karo)
```

- Sirf sawaal ka **matlab** (label) seekha jaata hai. Facts (price, pack, policy) kabhi chat se nahi aate, wo sirf staging data se aate hain.
- Bina `ok` ke kuch nahi seekhta. Private text (phone, email, instructions) hat jaata hai.
- Naya model dev/test par purane se kharab ho to promote nahi hota aur training file wapas ho jaati hai. Purana model `storage/intent-v1.previous.json` mein bacha rehta hai.

- Sirf **missed** sawaal save hote hain: kuch nahi mila (`no_answer`), ambiguous (`clarify`), data nahi hai (`unknown`, `missing_ingredients`, `unsupported`), order/offer maanga (`action`), conflict. Answers, replies, context, IP ya visitor ID kabhi save nahi hote.
- Privacy filter jis sawaal ko block karta hai (email, phone, password, instructions) wo save hi nahi hota. Har sawaal 200 characters tak kata jaata hai, aur file 5000 lines par purani lines hata deti hai.
- File `storage/review/misses.jsonl` (permission 600, Git mein nahi). Kahin bheji nahi jaati.
- `no_answer` sabse zaroori hai: wahi classifier, wording ya data ki kami dikhata hai. `unknown` zyada tar data ki kami hoti hai (jaise ingredients), usse admin ko batao.
- Production mein logging on karne se pehle visitors ko batao ki unke sawaal improvement ke liye save ho sakte hain.

## Poori website ke sawaal

CMS ka jo bhi text import hota hai (About, FAQs, Privacy, Terms, CSR, Campaigns, Blogs, Contact, Home) bot usse verbatim jawab deta hai.

- **Contact details** (email, phone, registered office, bulk/partnership topics) aur **"Also available on"** (Blinkit, Zepto, Instamart) `Contact` page aur home page se aate hain. Sirf brand ke apne `@winkies.co.in` email, `1800/1860` toll-free number aur `winkies.co.in` links public text mein allowed hain. Koi aur email, mobile number ya URL abhi bhi poora import rok deta hai.
- Jo sawaal fixed topics mein nahi aata (jaise "animal gelatin", "pest control", "Clean Ganga Fund", "grievance officer"), uske liye har section ko meaning aur shabdon se rank kiya jaata hai. Jawab tabhi dikhta hai jab dono sahi match karein. Model sirf asli sections mein se chunta hai, text khud nahi likhta.
- Delivery, return, refund, offers aur discount ke sawaal kabhi kisi nazdeeki section se answer nahi hote. Unke pages CMS mein khaali hain.
- Naya CMS content aane par `.venv/bin/python -m app.sync` chalao (staging se local copy). Koi sheet ya manual summary nahi chahiye.



## Koi bhi AI provider (Ollama ya online API)

Default mein local **Ollama** chalta hai, kuch set karne ki zaroorat nahi. Online API ke liye `.env` mein (ya Coolify ke environment mein) ye daalo. Template `.env.example` mein hai:

```
CHATBOT_PROVIDER=openai_compatible
CHATBOT_BASE_URL=https://.../v1
CHATBOT_CHAT_MODEL=...
CHATBOT_EMBEDDING_MODEL=...
CHATBOT_API_KEY=...        # sirf .env mein, kabhi chat ya code mein nahi
```

OpenAI, Gemini (OpenAI-compatible address), Groq, OpenRouter, vLLM, aur kisi aur server par Ollama (`/v1`) sab isi se chalte hain.

**Provider badalne ka tareeka (ek baar):**
1. `.env` mein upar ki settings daalo.
2. Naye embeddings banao: `.venv/bin/python -m app.sync` (staging par).
3. Classifier dobara train karo: `python -m app.train_intent`, phir `python -m app.train_intent --promote`.
4. Service restart karo.

Jab tak step 2-3 nahi hote, bot "unavailable" bolega, kyunki purane vectors naye model ke saath mel nahi khate.

**Dhyan rakho:**
- Online provider par visitor ke **sawaal us company ke server par jaate hain** (sirf wording aur sahi section chunne ke liye). Products ke facts abhi bhi sirf DB se aate hain, aur har jawab pehle ki tarah code se verify hota hai.
- Online provider par background warm-up band rehta hai (wo har snapshot par saikdon calls karta hai). Chaho to `CHATBOT_WARMUP=1`.
- Ye connector abhi tak **asli provider ke saath test nahi hua**. Tests sirf mock server se hain. Pehli baar apni key se ek chhota sa try karo (`quality` check) aur dekho.

## Galat jawab ka tareeka (har sawaal haath se mat dekho)

- `training/golden.tsv` me ek line = ek sawaal aur uska sahi nateeja. `.venv/bin/python -m app.golden` chalate hi sab sawaal live bot se poochhe jaate hain aur **sirf galat nikle wale** dikhte hain.
- Jab koi galat jawab mile, use ek baar theek karo aur golden.tsv me ek line jodo. Wo sawaal dobara kabhi haath se dekhna nahi padega.
- `tests/test_safety_sweep.py` data badalne/delete karne ke sainkdon tareeke khud banakar check karta hai ki sab refuse hote hain.
